"""Coordination and concurrency tests - T04, T05, T06, T07, T08, T09, T10.

All tests run against real PostgreSQL. Concurrency tests use independent
connections with committed setup data so that row locks are genuinely
contended (an uncommitted parent transaction would hide rows from other
connections).
"""

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import hash_password
from app.core.clock import get_server_time_utc
from app.core.errors import (
    CapacityConflictError,
    HoldExpiredError,
    IdempotencyMismatchError,
    InvalidInputError,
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
from app.models.facility import Capability, Facility, OperationalStatus, ResourceCapacity
from app.models.incident import ClinicalPayload, Incident, IncidentState, RankSnapshot
from app.models.user import Crew, User, UserRole
from app.repositories.coordination import CoordinationRepository
from app.schemas.hold import HoldRenewRequest
from app.schemas.hospital import ReadinessReportRequest
from app.schemas.incident import IncidentDiversionRequest
from app.schemas.request import (
    AlternateOfferAcceptRequest,
    AlternateOfferHospitalAcceptRequest,
    RequestAcceptRequest,
    RequestRejectRequest,
)
from app.services.coordination import CoordinationService
from app.services.incident import IncidentService
from app.services.readiness import ReadinessService

BUNDLE = {"CATH_LAB_SLOT": 1, "MONITORED_BED": 1, "RECEIVING_BAY": 1}


async def _make_request(
    session: AsyncSession,
    incident: Incident,
    facility: Facility,
    *,
    bundle: dict | None = None,
    expires_in_seconds: int = 60,
    eta_minutes: int | None = 25,
) -> Request:
    """Create a pending selected request for an incident."""
    incident.destination_facility_id = facility.id
    snapshot = RankSnapshot(
        incident_id=incident.id,
        destination_revision=incident.destination_revision,
        input_version_refs={},
        ruleset_version="test",
        policy_version="test",
        ranked=[{"facility_id": str(facility.id), "travel_minutes": eta_minutes}],
        excluded=[],
    )
    session.add(snapshot)
    await session.flush()
    request = Request(
        incident_id=incident.id,
        facility_id=facility.id,
        destination_revision=incident.destination_revision,
        state=RequestState.PENDING,
        kind=RequestKind.SELECTED,
        bundle=bundle if bundle is not None else dict(BUNDLE),
        rank_snapshot_id=snapshot.id,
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

        with pytest.raises(IdempotencyMismatchError):
            await service.accept_request(
                request.id,
                RequestAcceptRequest(
                    expected_request_version=2,
                    expected_destination_revision=incident_en_route.destination_revision,
                ),
                hospital_user,
                idempotency_key,
            )

        holds = await db_session.execute(
            text("SELECT COUNT(*) FROM holds WHERE incident_id = :incident_id"),
            {"incident_id": incident_en_route.id},
        )
        assert holds.scalar() == 1

        hold_events = await db_session.scalar(
            text(
                "SELECT COUNT(*) FROM incident_events WHERE incident_id = :incident_id AND event_type = 'hold.created'"
            ),
            {"incident_id": incident_en_route.id},
        )
        assert hold_events == 1

    @pytest.mark.parametrize("wrong_revision", [False, True])
    @pytest.mark.asyncio
    async def test_stale_version_reject(
        self,
        db_session,
        incident_en_route,
        facility,
        hospital_user,
        wrong_revision,
    ):
        """T06: a stale request version never allocates."""
        request = await _make_request(db_session, incident_en_route, facility)

        service = CoordinationService(db_session)
        with pytest.raises(StaleVersionError):
            await service.accept_request(
                request_id=request.id,
                data=RequestAcceptRequest(
                    expected_request_version=1 if wrong_revision else 99,
                    expected_destination_revision=incident_en_route.destination_revision
                    + int(wrong_revision),
                ),
                actor=hospital_user,
                idempotency_key=f"idem-{uuid4()}",
            )

        holds = await db_session.execute(
            text("SELECT COUNT(*) FROM holds WHERE incident_id = :incident_id"),
            {"incident_id": incident_en_route.id},
        )
        assert holds.scalar() == 0

    @pytest.mark.parametrize(
        ("eta", "expected_duration"), [(8, 1200), (25, 2100), (50, 3600), (51, None), (None, None)]
    )
    @pytest.mark.asyncio
    async def test_hold_expiry_uses_persisted_rank_eta(
        self,
        db_session,
        incident_en_route,
        facility,
        hospital_user,
        eta,
        expected_duration,
    ):
        request = await _make_request(db_session, incident_en_route, facility, eta_minutes=eta)
        service = CoordinationService(db_session)
        data = RequestAcceptRequest(
            expected_request_version=request.version,
            expected_destination_revision=request.destination_revision,
        )
        if expected_duration is None:
            with pytest.raises(InvalidInputError):
                await service.accept_request(request.id, data, hospital_user, str(uuid4()))
            assert (
                await service.coord_repo.get_active_hold_for_incident(incident_en_route.id) is None
            )
        else:
            start = await get_server_time_utc(db_session)
            response = await service.accept_request(request.id, data, hospital_user, str(uuid4()))
            hold = await db_session.get(Hold, UUID(response["hold_id"]))
            finish = await get_server_time_utc(db_session)
            assert hold.expires_at.isoformat() == response["expires_at"]
            assert start + timedelta(seconds=expected_duration) <= hold.expires_at
            assert hold.expires_at <= finish + timedelta(seconds=expected_duration)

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

    @pytest.mark.parametrize("expired", [True, False])
    @pytest.mark.asyncio
    async def test_timeout_or_reject_requires_both_alt_hospital_and_crew(
        self,
        db_session,
        incident_en_route,
        facility,
        hospital_user,
        crew_user,
        expired,
    ):
        """T09: a fallback creates no hold until hospital assent and crew confirmation."""
        incident_en_route.location_ref = "Andheri Station, Mumbai"
        facility.fixture_key = "HOSP_001"
        alternate = Facility(
            fixture_key="HOSP_002",
            display_name="Alternate synthetic facility",
            lat=facility.lat,
            lon=facility.lon,
            stabilization_status=facility.stabilization_status,
            simulated=True,
        )
        db_session.add(alternate)
        await db_session.flush()
        capability = facility.capabilities[0]
        db_session.add(
            Capability(
                facility_id=alternate.id,
                service_code="CATH_LAB",
                exists_status=capability.exists_status,
                staffed_status=capability.staffed_status,
                equipment_status=capability.equipment_status,
                operational_status=capability.operational_status,
                source=capability.source,
                observed_at=capability.observed_at,
            )
        )
        db_session.add_all(
            [
                ResourceCapacity(
                    facility_id=alternate.id,
                    resource_type=resource_type,
                    staffed_free_count=1,
                    operational_status=OperationalStatus.OPEN,
                    observed_at=datetime.now(timezone.utc),
                )
                for resource_type in BUNDLE
            ]
        )
        receiving_user = User(
            login=f"alternate-{uuid4()}",
            password_hash="synthetic",
            role=UserRole.HOSPITAL,
            facility_id=alternate.id,
            active=True,
        )
        db_session.add(receiving_user)
        pending = await _make_request(
            db_session, incident_en_route, facility, expires_in_seconds=-1 if expired else 60
        )
        old_revision = incident_en_route.destination_revision
        service = CoordinationService(db_session)
        if expired:
            await service.expire_request(pending.id)
            assert pending.state == RequestState.TIMED_OUT
        else:
            await service.reject_request(
                pending.id,
                RequestRejectRequest(
                    expected_request_version=pending.version,
                    expected_destination_revision=old_revision,
                    reason="CAPACITY_UNAVAILABLE",
                ),
                hospital_user,
                str(uuid4()),
            )
            assert pending.state == RequestState.REJECTED

        offer = await service.coord_repo.get_pending_request_for_incident(incident_en_route.id)
        assert offer is not None and offer.facility_id == alternate.id
        assert offer.kind == RequestKind.ALTERNATE
        assert offer.state == RequestState.PENDING
        assert pending.facility_id == incident_en_route.destination_facility_id
        with pytest.raises(InvalidTransitionError):
            await service.accept_alternate_offer(
                offer.id,
                AlternateOfferAcceptRequest(
                    expected_request_version=offer.version,
                    expected_destination_revision=old_revision,
                ),
                crew_user,
                str(uuid4()),
            )

        await service.hospital_accept_alternate_offer(
            offer.id,
            AlternateOfferHospitalAcceptRequest(
                expected_request_version=offer.version,
                expected_destination_revision=old_revision,
            ),
            receiving_user,
            str(uuid4()),
        )
        assert offer.state == RequestState.ACCEPTED_OFFER
        assert incident_en_route.destination_facility_id == facility.id
        assert incident_en_route.destination_revision == old_revision
        assert await service.coord_repo.get_active_hold_for_incident(incident_en_route.id) is None

        response = await service.accept_alternate_offer(
            offer.id,
            AlternateOfferAcceptRequest(
                expected_request_version=offer.version,
                expected_destination_revision=old_revision,
            ),
            crew_user,
            str(uuid4()),
        )
        hold = await service.coord_repo.get_active_hold_for_incident(incident_en_route.id)
        assert str(hold.id) == response["hold_id"]
        assert hold.facility_id == alternate.id
        assert incident_en_route.destination_facility_id == alternate.id
        assert incident_en_route.destination_revision == old_revision + 1
        assert offer.state == RequestState.ACCEPTED_HELD
        assert offer.kind == RequestKind.SELECTED
        assert offer.destination_revision == incident_en_route.destination_revision

    @pytest.mark.asyncio
    async def test_safety_diversion_without_hold(
        self,
        db_session,
        incident_en_route,
        facility,
        facility_no_cath,
        crew_user,
    ):
        """T10: diversion cancels an old pending request and does not require a new hold."""
        pending = await _make_request(db_session, incident_en_route, facility)
        old_revision = incident_en_route.destination_revision
        service = IncidentService(db_session)
        data = IncidentDiversionRequest(
            facility_id=facility_no_cath.id,
            expected_state_version=incident_en_route.state_version,
            expected_destination_revision=old_revision,
            reason="SAFETY_DIVERSION",
        )
        key = str(uuid4())
        result = await service.divert(incident_en_route.id, data, crew_user, key)
        replay = await service.divert(incident_en_route.id, data, crew_user, key)
        assert (
            result.destination_facility_id == replay.destination_facility_id == facility_no_cath.id
        )
        assert result.destination_revision == replay.destination_revision == old_revision + 1
        assert pending.state == RequestState.CANCELLED
        assert await service.coord_repo.get_active_hold_for_incident(incident_en_route.id) is None


class TestCapacityDropRace:
    """T07: a capacity drop flags affected holds at risk without revoking them."""

    @pytest.mark.parametrize("expires_during_wait", [False, True])
    @pytest.mark.asyncio
    async def test_accept_rechecks_after_a_real_capacity_lock_wait(
        self,
        test_engine,
        expires_during_wait,
    ):
        """Exercise actual writer contention and server expiry through independent PG connections."""
        async with AsyncSession(test_engine, expire_on_commit=False) as setup:
            facility = Facility(
                fixture_key=f"RACE_{uuid4()}",
                display_name="Synthetic race facility",
                lat=Decimal("19"),
                lon=Decimal("72"),
                simulated=True,
            )
            crew = Crew(demo_label=f"Race crew {uuid4()}")
            setup.add_all((facility, crew))
            await setup.flush()
            actor = User(
                login=f"race-{uuid4()}",
                password_hash="synthetic",
                role=UserRole.HOSPITAL,
                facility_id=facility.id,
                active=True,
            )
            incident = Incident(
                crew_id=crew.id,
                state=IncidentState.EN_ROUTE,
                location_ref="No fixture route",
                simulated=True,
            )
            setup.add_all((actor, incident))
            await setup.flush()
            now = await get_server_time_utc(setup)
            setup.add(
                ClinicalPayload(
                    incident_id=incident.id,
                    pathway_code="STEMI_SUSPECTED",
                    acuity_code="RED",
                    observed_at=now,
                )
            )
            setup.add_all(
                [
                    ResourceCapacity(
                        facility_id=facility.id,
                        resource_type=resource,
                        staffed_free_count=1,
                        operational_status=OperationalStatus.OPEN,
                        observed_at=now,
                    )
                    for resource in BUNDLE
                ]
            )
            request = await _make_request(
                setup, incident, facility, expires_in_seconds=5 if expires_during_wait else 60
            )
            await setup.commit()

        try:
            async with (
                AsyncSession(test_engine, expire_on_commit=False) as writer,
                AsyncSession(test_engine, expire_on_commit=False) as accepter,
            ):
                await CoordinationRepository(writer).lock_capacities_for_bundle(
                    facility.id, ["CATH_LAB_SLOT"]
                )
                pid = await accepter.scalar(text("SELECT pg_backend_pid()"))
                acceptance = asyncio.create_task(
                    CoordinationService(accepter).accept_request(
                        request.id,
                        RequestAcceptRequest(
                            expected_request_version=request.version,
                            expected_destination_revision=request.destination_revision,
                        ),
                        actor,
                        str(uuid4()),
                    )
                )

                async def wait_for_blocked() -> None:
                    async with AsyncSession(test_engine) as observer:
                        while not await observer.scalar(
                            text("SELECT cardinality(pg_blocking_pids(:pid)) > 0"),
                            {"pid": pid},
                        ):
                            if acceptance.done():
                                pytest.fail(
                                    "Acceptance completed before contending for a capacity lock"
                                )
                            await asyncio.sleep(0.01)

                try:
                    await asyncio.wait_for(wait_for_blocked(), 4)
                    if expires_during_wait:
                        remaining = (
                            request.expires_at - await get_server_time_utc(writer)
                        ).total_seconds()
                        await writer.execute(
                            text("SELECT pg_sleep(:seconds)"), {"seconds": max(0.0, remaining)}
                        )
                        await writer.commit()
                    else:
                        await ReadinessService(writer).submit_readiness(
                            facility.id,
                            ReadinessReportRequest(
                                resource_type="CATH_LAB_SLOT",
                                source_event_id=str(uuid4()),
                                expected_capacity_version=1,
                                observed_at=await get_server_time_utc(writer),
                                count=0,
                                operational_status=OperationalStatus.CLOSED,
                            ),
                            actor,
                        )
                    with pytest.raises(
                        RequestExpiredError if expires_during_wait else CapacityConflictError
                    ):
                        await asyncio.wait_for(acceptance, 5)
                finally:
                    if not acceptance.done():
                        acceptance.cancel()
                        await asyncio.gather(acceptance, return_exceptions=True)

                assert (
                    await CoordinationRepository(accepter).get_active_hold_for_incident(incident.id)
                    is None
                )
                state = await accepter.scalar(select(Request.state).where(Request.id == request.id))
                assert state == (
                    RequestState.TIMED_OUT
                    if expires_during_wait
                    else RequestState.CAPACITY_CONFLICT
                )
        finally:
            await _cleanup(test_engine, facility.id, crew.id, [actor.id])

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
