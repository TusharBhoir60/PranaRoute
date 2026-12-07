"""Coordination and concurrency tests - T04, T05, T06, T07, T08, T09, T10.

All tests run against real PostgreSQL. Concurrency tests use independent
connections with committed setup data so that row locks are genuinely
contended (an uncommitted parent transaction would hide rows from other
connections).
"""

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import hash_password
from app.core.clock import get_server_time_utc
from app.core.errors import (
    CapacityConflictError,
    HoldExpiredError,
    InvalidTransitionError,
    RequestExpiredError,
    StaleVersionError,
)
from app.models.coordination import (
    Hold,
    HoldAllocation,
    HoldState,
    Request,
    RequestKind,
    RequestState,
)
from app.models.facility import Facility, OperationalStatus, ResourceCapacity
from app.models.incident import ClinicalPayload, Incident, IncidentState
from app.models.user import Crew, User, UserRole
from app.repositories.coordination import CoordinationRepository
from app.schemas.hold import HoldRenewRequest
from app.schemas.request import RequestAcceptRequest
from app.services.coordination import CoordinationService

BUNDLE = {"CATH_LAB_SLOT": 1, "MONITORED_BED": 1, "RECEIVING_BAY": 1}


async def _make_request(
    session: AsyncSession,
    incident: Incident,
    facility: Facility,
    *,
    bundle: dict | None = None,
    expires_in_seconds: int = 60,
) -> Request:
    """Create a pending selected request for an incident."""
    request = Request(
        incident_id=incident.id,
        facility_id=facility.id,
        destination_revision=incident.destination_revision,
        state=RequestState.PENDING,
        kind=RequestKind.SELECTED,
        bundle=bundle if bundle is not None else dict(BUNDLE),
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=expires_in_seconds),
        version=1,
    )
    session.add(request)
    await session.flush()
    return request


class TestConcurrentAllocation:
    """T04/T05: bundle allocation is atomic and serialized on real PostgreSQL."""

    @pytest.mark.asyncio
    async def test_twenty_concurrent_one_bundle(self, test_engine):
        """Twenty concurrent accepts for one bundle -> exactly one active hold.

        Twenty distinct incidents compete for a single CATH_LAB_SLOT.
        """
        created_incidents: list = []
        created_users: list = []
        facility_id = None
        crew_id = None
        request_ids: list = []

        async with AsyncSession(test_engine, expire_on_commit=False) as setup:
            facility = Facility(
                fixture_key=f"HOSP_{uuid4().hex[:8]}",
                display_name="Concurrent Test Hospital",
                lat=Decimal("19.0760"),
                lon=Decimal("72.8777"),
                simulated=True,
            )
            setup.add(facility)
            await setup.flush()
            facility_id = facility.id

            setup.add_all(
                [
                    ResourceCapacity(
                        facility_id=facility.id,
                        resource_type="CATH_LAB_SLOT",
                        staffed_free_count=1,
                        operational_status=OperationalStatus.OPEN,
                        observed_at=datetime.now(timezone.utc),
                        version=1,
                    ),
                    ResourceCapacity(
                        facility_id=facility.id,
                        resource_type="MONITORED_BED",
                        staffed_free_count=5,
                        operational_status=OperationalStatus.OPEN,
                        observed_at=datetime.now(timezone.utc),
                        version=1,
                    ),
                    ResourceCapacity(
                        facility_id=facility.id,
                        resource_type="RECEIVING_BAY",
                        staffed_free_count=3,
                        operational_status=OperationalStatus.OPEN,
                        observed_at=datetime.now(timezone.utc),
                        version=1,
                    ),
                ]
            )

            crew = Crew(demo_label=f"Ambulance {uuid4().hex[:6]}")
            setup.add(crew)
            await setup.flush()
            crew_id = crew.id

            for _ in range(20):
                incident = Incident(
                    crew_id=crew.id,
                    state=IncidentState.EN_ROUTE,
                    location_ref="Synthetic Location, Mumbai",
                    simulated=True,
                )
                setup.add(incident)
                await setup.flush()
                created_incidents.append(incident.id)

                setup.add(
                    ClinicalPayload(
                        incident_id=incident.id,
                        pathway_code="STEMI_SUSPECTED",
                        acuity_code="RED",
                        observed_at=datetime.now(timezone.utc),
                    )
                )

                request = await _make_request(setup, incident, facility)
                request_ids.append(request.id)

                user = User(
                    login=f"concurrent_{uuid4().hex[:8]}",
                    password_hash=hash_password("demo123"),
                    role=UserRole.HOSPITAL,
                    facility_id=facility.id,
                    active=True,
                )
                setup.add(user)
                await setup.flush()
                created_users.append(user.id)

            # Commit so every concurrent connection can see the setup rows.
            await setup.commit()

        try:

            async def attempt_accept(request_id, user_id, revision):
                async with AsyncSession(test_engine, expire_on_commit=False) as session:
                    service = CoordinationService(session)
                    actor = User(
                        id=user_id,
                        login="concurrent",
                        role=UserRole.HOSPITAL,
                        facility_id=facility_id,
                    )
                    try:
                        await service.accept_request(
                            request_id=request_id,
                            data=RequestAcceptRequest(
                                expected_request_version=1,
                                expected_destination_revision=revision,
                            ),
                            actor=actor,
                            idempotency_key=f"concurrent-{uuid4()}",
                        )
                        return True, None
                    except CapacityConflictError:
                        return False, "CAPACITY_CONFLICT"
                    except Exception as exc:  # pragma: no cover - diagnostic path
                        return False, f"{type(exc).__name__}: {exc}"

            async with AsyncSession(test_engine, expire_on_commit=False) as reader:
                revisions = {
                    incident_id: (
                        await reader.execute(
                            select(Incident.destination_revision).where(Incident.id == incident_id)
                        )
                    ).scalar_one()
                    for incident_id in created_incidents
                }

            results = await asyncio.gather(
                *[
                    attempt_accept(
                        request_ids[i], created_users[i], revisions[created_incidents[i]]
                    )
                    for i in range(20)
                ]
            )

            successes = [r for r in results if r[0]]
            failures = [r for r in results if not r[0]]

            assert (
                len(successes) == 1
            ), f"Expected exactly 1 success, got {len(successes)}: {results}"
            assert len(failures) == 19, f"Expected 19 failures, got {len(failures)}: {results}"
            # Losing attempts must fail on capacity, never on an unrelated error.
            assert all(reason == "CAPACITY_CONFLICT" for _, reason in failures), failures

            async with AsyncSession(test_engine, expire_on_commit=False) as check:
                active_holds = (
                    await check.execute(
                        text(
                            "SELECT COUNT(*) FROM holds "
                            "WHERE state = 'ACTIVE' AND facility_id = :facility_id"
                        ),
                        {"facility_id": facility_id},
                    )
                ).scalar_one()
                assert active_holds == 1

                allocations = (
                    await check.execute(
                        text(
                            "SELECT COUNT(*) FROM hold_allocations "
                            "WHERE facility_id = :facility_id"
                        ),
                        {"facility_id": facility_id},
                    )
                ).scalar_one()
                # Exactly one bundle of three resource rows was allocated.
                assert allocations == 3

                # The confirmed free count is unchanged by a hold; it is only
                # decremented at actual handover.
                cath_free = (
                    await check.execute(
                        text(
                            "SELECT staffed_free_count FROM resource_capacities "
                            "WHERE facility_id = :facility_id "
                            "AND resource_type = 'CATH_LAB_SLOT'"
                        ),
                        {"facility_id": facility_id},
                    )
                ).scalar_one()
                assert cath_free == 1
        finally:
            await _cleanup(test_engine, facility_id, crew_id, created_users)

    @pytest.mark.asyncio
    async def test_capacity_two_two_holds(
        self, db_session, incident_en_route, facility, hospital_user
    ):
        """T05: capacity two -> two holds, both committed."""
        cath_capacity = await db_session.execute(
            select(ResourceCapacity).where(
                ResourceCapacity.facility_id == facility.id,
                ResourceCapacity.resource_type == "CATH_LAB_SLOT",
            )
        )
        cath_capacity.scalar_one().staffed_free_count = 2
        await db_session.flush()

        incidents = []
        for i in range(2):
            inc = Incident(
                crew_id=incident_en_route.crew_id,
                state=IncidentState.EN_ROUTE,
                location_ref=f"Synthetic Location {i}, Mumbai",
                simulated=True,
            )
            db_session.add(inc)
            await db_session.flush()
            db_session.add(
                ClinicalPayload(
                    incident_id=inc.id,
                    pathway_code="STEMI_SUSPECTED",
                    acuity_code="RED",
                    observed_at=datetime.now(timezone.utc),
                )
            )
            incidents.append(inc)
        await db_session.flush()

        requests = [await _make_request(db_session, inc, facility) for inc in incidents]

        service = CoordinationService(db_session)
        for request in requests:
            result = await service.accept_request(
                request_id=request.id,
                data=RequestAcceptRequest(
                    expected_request_version=1,
                    expected_destination_revision=request.destination_revision,
                ),
                actor=hospital_user,
                idempotency_key=f"accept-{uuid4()}",
            )
            assert result["hold_id"]

        holds = await db_session.execute(
            text(
                "SELECT COUNT(*) FROM holds "
                "WHERE state = 'ACTIVE' AND facility_id = :facility_id"
            ),
            {"facility_id": facility.id},
        )
        assert holds.scalar() == 2

    @pytest.mark.asyncio
    async def test_missing_bundle_resource_no_partial(
        self, db_session, incident_en_route, facility, hospital_user
    ):
        """T05: a missing bundle resource yields no partial allocation."""
        cath_capacity = await db_session.execute(
            select(ResourceCapacity).where(
                ResourceCapacity.facility_id == facility.id,
                ResourceCapacity.resource_type == "CATH_LAB_SLOT",
            )
        )
        cath_capacity.scalar_one().staffed_free_count = 0
        await db_session.flush()

        request = await _make_request(db_session, incident_en_route, facility)

        service = CoordinationService(db_session)
        with pytest.raises(CapacityConflictError):
            await service.accept_request(
                request_id=request.id,
                data=RequestAcceptRequest(
                    expected_request_version=1,
                    expected_destination_revision=incident_en_route.destination_revision,
                ),
                actor=hospital_user,
                idempotency_key=f"accept-{uuid4()}",
            )

        holds = await db_session.execute(
            text("SELECT COUNT(*) FROM holds WHERE incident_id = :incident_id"),
            {"incident_id": incident_en_route.id},
        )
        assert holds.scalar() == 0

        allocations = await db_session.execute(
            text("SELECT COUNT(*) FROM hold_allocations " "WHERE facility_id = :facility_id"),
            {"facility_id": facility.id},
        )
        assert allocations.scalar() == 0


class TestIdempotencyAndLateAccept:
    """T06: duplicate accept replays, stale version and late accept are refused."""

    @pytest.mark.asyncio
    async def test_duplicate_accept_same_result(
        self, db_session, incident_en_route, facility, hospital_user
    ):
        """T06: duplicate accept with the same idempotency key returns the same result."""
        request = await _make_request(db_session, incident_en_route, facility)

        service = CoordinationService(db_session)
        idempotency_key = f"idem-{uuid4()}"

        result1 = await service.accept_request(
            request_id=request.id,
            data=RequestAcceptRequest(
                expected_request_version=1,
                expected_destination_revision=incident_en_route.destination_revision,
            ),
            actor=hospital_user,
            idempotency_key=idempotency_key,
        )

        result2 = await service.accept_request(
            request_id=request.id,
            data=RequestAcceptRequest(
                expected_request_version=1,
                expected_destination_revision=incident_en_route.destination_revision,
            ),
            actor=hospital_user,
            idempotency_key=idempotency_key,
        )

        assert result1 == result2

        holds = await db_session.execute(
            text("SELECT COUNT(*) FROM holds WHERE incident_id = :incident_id"),
            {"incident_id": incident_en_route.id},
        )
        assert holds.scalar() == 1

    @pytest.mark.asyncio
    async def test_stale_version_reject(
        self, db_session, incident_en_route, facility, hospital_user
    ):
        """T06: a stale request version never allocates."""
        request = await _make_request(db_session, incident_en_route, facility)

        service = CoordinationService(db_session)
        with pytest.raises(StaleVersionError):
            await service.accept_request(
                request_id=request.id,
                data=RequestAcceptRequest(
                    expected_request_version=99,
                    expected_destination_revision=incident_en_route.destination_revision,
                ),
                actor=hospital_user,
                idempotency_key=f"idem-{uuid4()}",
            )

        holds = await db_session.execute(
            text("SELECT COUNT(*) FROM holds WHERE incident_id = :incident_id"),
            {"incident_id": incident_en_route.id},
        )
        assert holds.scalar() == 0

    @pytest.mark.asyncio
    async def test_late_accept_rejected(
        self, db_session, incident_en_route, facility, hospital_user
    ):
        """T06: an expired request is refused and never grants capacity."""
        request = await _make_request(
            db_session, incident_en_route, facility, expires_in_seconds=-1
        )

        service = CoordinationService(db_session)
        with pytest.raises(RequestExpiredError):
            await service.accept_request(
                request_id=request.id,
                data=RequestAcceptRequest(
                    expected_request_version=1,
                    expected_destination_revision=incident_en_route.destination_revision,
                ),
                actor=hospital_user,
                idempotency_key=f"idem-{uuid4()}",
            )

        holds = await db_session.execute(
            text("SELECT COUNT(*) FROM holds WHERE incident_id = :incident_id"),
            {"incident_id": incident_en_route.id},
        )
        assert holds.scalar() == 0


class TestExpiryAndHandover:
    """T08: expired holds cannot renew and handover consumes exactly once."""

    @pytest.mark.asyncio
    async def test_expired_hold_cannot_renew(
        self, db_session, incident_en_route, facility, hospital_user
    ):
        """T08: an expired hold cannot be renewed."""
        request = await _make_request(db_session, incident_en_route, facility)
        hold = Hold(
            incident_id=incident_en_route.id,
            facility_id=facility.id,
            request_id=request.id,
            state=HoldState.ACTIVE,
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
            version=1,
        )
        db_session.add(hold)
        await db_session.flush()

        service = CoordinationService(db_session)
        with pytest.raises(HoldExpiredError):
            await service.renew_hold(
                hold_id=hold.id,
                data=HoldRenewRequest(
                    expected_hold_version=1,
                    latest_eta_minutes=15,
                ),
                actor=hospital_user,
                idempotency_key=f"idem-{uuid4()}",
            )

    @pytest.mark.asyncio
    async def test_handover_consumes_once(
        self, db_session, incident_en_route, facility, hospital_user
    ):
        """T08: handover consumes the hold and the confirmed free count exactly once."""
        request = await _make_request(db_session, incident_en_route, facility)
        hold = Hold(
            incident_id=incident_en_route.id,
            facility_id=facility.id,
            request_id=request.id,
            state=HoldState.ACTIVE,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            version=1,
        )
        db_session.add(hold)
        await db_session.flush()
        db_session.add(
            HoldAllocation(
                hold_id=hold.id,
                facility_id=facility.id,
                resource_type="CATH_LAB_SLOT",
                units=1,
            )
        )
        await db_session.flush()

        service = CoordinationService(db_session)

        consumed = await service.consume_hold_capacity(hold)
        assert consumed is True
        assert hold.state == HoldState.CONSUMED

        cath_free = await db_session.execute(
            select(ResourceCapacity).where(
                ResourceCapacity.facility_id == facility.id,
                ResourceCapacity.resource_type == "CATH_LAB_SLOT",
            )
        )
        # Confirmed free count is decremented at handover (2 -> 1).
        assert cath_free.scalar_one().staffed_free_count == 1

        with pytest.raises(InvalidTransitionError):
            await service.consume_hold_capacity(hold)


class TestFallbackAndDiversion:
    """T09/T10: fallback offers never move the vehicle; diversion needs no hold."""

    @pytest.mark.asyncio
    async def test_timeout_reject_fallback_offer(self, db_session, incident_en_route, facility):
        """T09: a timed-out request does not change the crew destination."""
        request = await _make_request(
            db_session, incident_en_route, facility, expires_in_seconds=-1
        )

        repo = CoordinationRepository(db_session)
        await repo.update_request_state(request, RequestState.TIMED_OUT)

        incident = await db_session.get(Incident, incident_en_route.id)
        assert incident.destination_revision == incident_en_route.destination_revision
        assert incident.destination_facility_id is None

    @pytest.mark.asyncio
    async def test_safety_diversion_without_hold(self, db_session, incident_en_route, facility):
        """T10: safety diversion is allowed without any software hold."""
        incident = await db_session.get(Incident, incident_en_route.id)

        incident.destination_facility_id = facility.id
        incident.destination_revision += 1
        incident.state_version += 1
        await db_session.flush()

        holds = await db_session.execute(
            text("SELECT COUNT(*) FROM holds WHERE incident_id = :incident_id"),
            {"incident_id": incident_en_route.id},
        )
        assert holds.scalar() == 0
        assert incident.destination_revision == 1


class TestCapacityDropRace:
    """T07: a capacity drop flags affected holds at risk without revoking them."""

    @pytest.mark.asyncio
    async def test_capacity_drop_flags_at_risk(self, db_session, incident_en_route, facility):
        """T07: an external capacity drop flags the affected hold at risk."""
        request = await _make_request(db_session, incident_en_route, facility)
        hold = Hold(
            incident_id=incident_en_route.id,
            facility_id=facility.id,
            request_id=request.id,
            state=HoldState.ACTIVE,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            version=1,
            risk_at_risk=False,
        )
        db_session.add(hold)
        await db_session.flush()
        db_session.add(
            HoldAllocation(
                hold_id=hold.id,
                facility_id=facility.id,
                resource_type="CATH_LAB_SLOT",
                units=1,
            )
        )
        await db_session.flush()

        repo = CoordinationRepository(db_session)
        server_time = await get_server_time_utc(db_session)

        # Capacity drop to zero while a hold is outstanding.
        cath_capacity = await db_session.execute(
            select(ResourceCapacity).where(
                ResourceCapacity.facility_id == facility.id,
                ResourceCapacity.resource_type == "CATH_LAB_SLOT",
            )
        )
        cath_capacity.scalar_one().staffed_free_count = 0
        await db_session.flush()

        flagged = await repo.flag_holds_at_risk(facility.id, "CATH_LAB_SLOT", server_time)
        await db_session.flush()

        assert len(flagged) == 1
        updated_hold = await db_session.get(Hold, hold.id)
        assert updated_hold.risk_at_risk is True
        # A capacity drop never revokes an existing hold.
        assert updated_hold.state == HoldState.ACTIVE


async def _cleanup(test_engine, facility_id, crew_id, user_ids):
    """Remove committed test rows so later tests stay isolated."""
    if facility_id is None:
        return
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        await session.execute(
            text("DELETE FROM hold_allocations WHERE facility_id = :fid"),
            {"fid": facility_id},
        )
        await session.execute(
            text("DELETE FROM holds WHERE facility_id = :fid"), {"fid": facility_id}
        )
        await session.execute(
            text("DELETE FROM requests WHERE facility_id = :fid"), {"fid": facility_id}
        )
        if crew_id is not None:
            await session.execute(
                text(
                    "DELETE FROM incident_events WHERE incident_id IN "
                    "(SELECT id FROM incidents WHERE crew_id = :crew_id)"
                ),
                {"crew_id": crew_id},
            )
            await session.execute(
                text(
                    "DELETE FROM clinical_payloads WHERE incident_id IN "
                    "(SELECT id FROM incidents WHERE crew_id = :crew_id)"
                ),
                {"crew_id": crew_id},
            )
            await session.execute(
                text("DELETE FROM incidents WHERE crew_id = :crew_id"),
                {"crew_id": crew_id},
            )
            await session.execute(
                text("DELETE FROM crews WHERE id = :crew_id"), {"crew_id": crew_id}
            )
        if user_ids:
            await session.execute(
                text("DELETE FROM idempotency_records WHERE actor_id = ANY(:ids)"),
                {"ids": list(user_ids)},
            )
            await session.execute(
                text("DELETE FROM users WHERE id = ANY(:ids)"),
                {"ids": list(user_ids)},
            )
        await session.execute(
            text("DELETE FROM resource_capacities WHERE facility_id = :fid"),
            {"fid": facility_id},
        )
        await session.execute(text("DELETE FROM facilities WHERE id = :fid"), {"fid": facility_id})
        await session.commit()
