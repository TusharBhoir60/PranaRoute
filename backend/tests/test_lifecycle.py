"""Lifecycle correctness tests for requests, holds and handover.

These cover the paths that were broken or not wired into the running system:

- creating a request (the idempotency hash could not serialise UUIDs),
- idempotent replay of renew and release,
- a capacity drop that reaches the running system and flags affected holds,
- handover that consumes the hold exactly once and never fakes a consumption.

All tests run against real PostgreSQL.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import InvalidTransitionError
from app.models.coordination import Hold, HoldAllocation, HoldState, RequestState
from app.models.events import Audit
from app.models.facility import Facility, OperationalStatus, ResourceCapacity
from app.models.incident import (
    HandoverAccountingStatus,
    Incident,
    IncidentState,
    RankSnapshot,
)
from app.models.user import User
from app.repositories.coordination import CoordinationRepository
from app.schemas.hold import HoldReleaseRequest, HoldRenewRequest
from app.schemas.hospital import ReadinessReportRequest
from app.schemas.incident import IncidentDestinationRequest, IncidentHandoverRequest
from app.schemas.request import RequestAcceptRequest, RequestCreate
from app.services.coordination import CoordinationService
from app.services.incident import IncidentService
from app.services.readiness import ReadinessService


async def _rank_snapshot(db_session: AsyncSession, incident: Incident, facility: Facility):
    """Persist a rank snapshot that contains the facility."""
    incident.destination_facility_id = facility.id
    snapshot = RankSnapshot(
        incident_id=incident.id,
        destination_revision=incident.destination_revision,
        input_version_refs={},
        ruleset_version="test-rules-v1",
        policy_version="test-policy-v1",
        ranked=[{"facility_id": str(facility.id), "travel_minutes": 25}],
        excluded=[],
    )
    db_session.add(snapshot)
    await db_session.flush()
    return snapshot


async def _accepted_hold(
    db_session: AsyncSession,
    incident: Incident,
    facility: Facility,
    hospital_user: User,
) -> Hold:
    """Create a request, accept it and return the resulting hold."""
    snapshot = await _rank_snapshot(db_session, incident, facility)
    service = CoordinationService(db_session)

    request = await service.create_request(
        incident_id=incident.id,
        data=RequestCreate(
            facility_id=facility.id,
            expected_state_version=incident.state_version,
            expected_destination_revision=incident.destination_revision,
            rank_snapshot_id=snapshot.id,
        ),
        actor=hospital_user,
        idempotency_key=f"create-{uuid4()}",
    )

    result = await service.accept_request(
        request_id=request.id,
        data=RequestAcceptRequest(
            expected_request_version=1,
            expected_destination_revision=request.destination_revision,
        ),
        actor=hospital_user,
        idempotency_key=f"accept-{uuid4()}",
    )

    hold = await db_session.get(Hold, uuid_from(result["hold_id"]))
    assert hold is not None
    return hold


def uuid_from(value: str):
    """Parse a UUID string."""
    from uuid import UUID

    return UUID(value)


async def _free_count(db_session: AsyncSession, facility: Facility, resource_type: str) -> int:
    result = await db_session.execute(
        select(ResourceCapacity).where(
            ResourceCapacity.facility_id == facility.id,
            ResourceCapacity.resource_type == resource_type,
        )
    )
    return result.scalar_one().staffed_free_count


class TestRequestCreation:
    """The request creation path must work and must be replay safe."""

    @pytest.mark.asyncio
    async def test_create_request_and_replay(
        self, db_session, incident_en_route, facility, hospital_user
    ):
        """A request is created once and a replay returns the same request."""
        snapshot = await _rank_snapshot(db_session, incident_en_route, facility)
        service = CoordinationService(db_session)
        data = RequestCreate(
            facility_id=facility.id,
            expected_state_version=incident_en_route.state_version,
            expected_destination_revision=incident_en_route.destination_revision,
            rank_snapshot_id=snapshot.id,
        )
        key = f"create-{uuid4()}"

        request = await service.create_request(
            incident_id=incident_en_route.id,
            data=data,
            actor=hospital_user,
            idempotency_key=key,
        )

        assert request.state == RequestState.PENDING
        assert request.bundle["CATH_LAB_SLOT"] == 1

        replay = await service.create_request(
            incident_id=incident_en_route.id,
            data=data,
            actor=hospital_user,
            idempotency_key=key,
        )
        assert replay.id == request.id

        count = await db_session.execute(
            text("SELECT COUNT(*) FROM requests WHERE incident_id = :incident_id"),
            {"incident_id": incident_en_route.id},
        )
        assert count.scalar_one() == 1


class TestHoldIdempotency:
    """Renew and release must replay instead of failing on a stale version."""

    @pytest.mark.asyncio
    async def test_renew_hold_replay(self, db_session, incident_en_route, facility, hospital_user):
        """Replaying a renew returns the same hold and does not renew twice."""
        hold = await _accepted_hold(db_session, incident_en_route, facility, hospital_user)
        service = CoordinationService(db_session)
        key = f"renew-{uuid4()}"
        data = HoldRenewRequest(expected_hold_version=1, latest_eta_minutes=15)

        first = await service.renew_hold(
            hold_id=hold.id, data=data, actor=hospital_user, idempotency_key=key
        )
        first_expiry = first.expires_at
        first_version = first.version

        second = await service.renew_hold(
            hold_id=hold.id, data=data, actor=hospital_user, idempotency_key=key
        )

        assert second.expires_at == first_expiry
        assert second.version == first_version

    @pytest.mark.asyncio
    async def test_release_hold_replay(
        self, db_session, incident_en_route, facility, hospital_user
    ):
        """Replaying a release returns the released hold and releases once."""
        hold = await _accepted_hold(db_session, incident_en_route, facility, hospital_user)
        service = CoordinationService(db_session)
        key = f"release-{uuid4()}"
        data = HoldReleaseRequest(expected_hold_version=1, reason="route changed")

        first = await service.release_hold(
            hold_id=hold.id, data=data, actor=hospital_user, idempotency_key=key
        )
        assert first.state == HoldState.RELEASED

        second = await service.release_hold(
            hold_id=hold.id, data=data, actor=hospital_user, idempotency_key=key
        )

        assert second.state == HoldState.RELEASED
        assert second.version == first.version


class TestCapacityDropReconciliation:
    """A capacity drop must reach the running system and flag the holds."""

    @pytest.mark.asyncio
    async def test_readiness_drop_flags_hold_at_risk(
        self, db_session, incident_en_route, facility, hospital_user
    ):
        """A readiness report that lowers the count flags the affected hold."""
        hold = await _accepted_hold(db_session, incident_en_route, facility, hospital_user)

        service = ReadinessService(db_session)
        await service.submit_readiness(
            facility_id=facility.id,
            data=ReadinessReportRequest(
                resource_type="CATH_LAB_SLOT",
                source_event_id=f"pulse-{uuid4().hex[:8]}",
                count=0,
                operational_status=OperationalStatus.OPEN,
                observed_at=datetime.now(timezone.utc),
            ),
            actor=hospital_user,
        )

        updated = await db_session.get(Hold, hold.id)
        assert updated.risk_at_risk is True
        # A capacity drop never revokes the hold.
        assert updated.state == HoldState.ACTIVE

        events = await db_session.execute(
            text(
                "SELECT COUNT(*) FROM incident_events "
                "WHERE incident_id = :incident_id AND event_type = 'hold.at_risk'"
            ),
            {"incident_id": incident_en_route.id},
        )
        assert events.scalar_one() == 1

    @pytest.mark.asyncio
    async def test_only_the_deficient_resource_is_flagged(
        self, db_session, incident_en_route, facility
    ):
        """A hold with several resources is only flagged for the deficient one."""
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
        db_session.add_all(
            [
                HoldAllocation(
                    hold_id=hold.id,
                    facility_id=facility.id,
                    resource_type="CATH_LAB_SLOT",
                    units=1,
                ),
                HoldAllocation(
                    hold_id=hold.id,
                    facility_id=facility.id,
                    resource_type="MONITORED_BED",
                    units=1,
                ),
            ]
        )
        await db_session.flush()

        # The monitored bed has one free unit for one held unit: still covered.
        bed = await db_session.execute(
            select(ResourceCapacity).where(
                ResourceCapacity.facility_id == facility.id,
                ResourceCapacity.resource_type == "MONITORED_BED",
            )
        )
        bed.scalar_one().staffed_free_count = 1
        # The cath lab has no free unit left.
        cath = await db_session.execute(
            select(ResourceCapacity).where(
                ResourceCapacity.facility_id == facility.id,
                ResourceCapacity.resource_type == "CATH_LAB_SLOT",
            )
        )
        cath.scalar_one().staffed_free_count = 0
        await db_session.flush()

        repo = CoordinationRepository(db_session)
        server_time = await db_session.execute(text("SELECT clock_timestamp()"))
        now = server_time.scalar_one()

        assert await repo.flag_holds_at_risk(facility.id, "MONITORED_BED", now) == []

        flagged = await repo.flag_holds_at_risk(facility.id, "CATH_LAB_SLOT", now)
        assert len(flagged) == 1

        updated = await db_session.get(Hold, hold.id)
        assert updated.risk_at_risk is True


async def _make_request(
    session: AsyncSession,
    incident: Incident,
    facility: Facility,
    *,
    bundle: dict | None = None,
    expires_in_seconds: int = 60,
):
    """Create a pending selected request for an incident."""
    from app.models.coordination import Request, RequestKind

    request = Request(
        incident_id=incident.id,
        facility_id=facility.id,
        destination_revision=incident.destination_revision,
        state=RequestState.PENDING,
        kind=RequestKind.SELECTED,
        bundle=bundle if bundle is not None else {"CATH_LAB_SLOT": 1},
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=expires_in_seconds),
        version=1,
    )
    session.add(request)
    await session.flush()
    return request


class TestHandoverConsumption:
    """Handover consumes the hold exactly once and never fakes a consumption."""

    @pytest.mark.asyncio
    async def test_handover_consumes_hold_once(
        self, db_session, incident_en_route, facility, hospital_user
    ):
        """The handover consumes the hold and decrements the count exactly once."""
        hold = await _accepted_hold(db_session, incident_en_route, facility, hospital_user)
        free_before = await _free_count(db_session, facility, "CATH_LAB_SLOT")

        incident = await db_session.get(Incident, incident_en_route.id)
        incident.state = IncidentState.ARRIVED
        await db_session.flush()

        service = IncidentService(db_session)
        data = IncidentHandoverRequest(
            expected_state_version=incident.state_version,
            acknowledgement=True,
        )
        key = str(uuid4())
        result = await service.handover(
            incident_id=incident.id,
            data=data,
            actor=hospital_user,
            idempotency_key=key,
        )
        replay = await service.handover(incident.id, data, hospital_user, key)

        assert result.state == IncidentState.HANDED_OVER
        assert result.handover_accounting_status == HandoverAccountingStatus.CONSUMED
        assert replay.state_version == result.state_version
        audit = (
            await db_session.scalars(select(Audit).where(Audit.target_ref == str(incident.id)))
        ).one()
        assert audit.actor_id == hospital_user.id
        assert audit.action == "incident.handed_over"
        assert audit.reason_code == "CONSUMED"

        consumed = await db_session.get(Hold, hold.id)
        assert consumed.state == HoldState.CONSUMED
        assert await _free_count(db_session, facility, "CATH_LAB_SLOT") == free_before - 1

        # A second handover is refused and never consumes a second time.
        with pytest.raises(InvalidTransitionError):
            await service.handover(
                incident_id=incident.id,
                data=IncidentHandoverRequest(
                    expected_state_version=result.state_version,
                    acknowledgement=True,
                ),
                actor=hospital_user,
            )

        assert await _free_count(db_session, facility, "CATH_LAB_SLOT") == free_before - 1

    @pytest.mark.asyncio
    async def test_handover_with_expired_hold_is_unreconciled(
        self, db_session, incident_en_route, facility, hospital_user
    ):
        """An expired hold is not revived: the handover records UNRECONCILED."""
        hold = await _accepted_hold(db_session, incident_en_route, facility, hospital_user)
        hold.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        await db_session.flush()
        free_before = await _free_count(db_session, facility, "CATH_LAB_SLOT")

        incident = await db_session.get(Incident, incident_en_route.id)
        incident.state = IncidentState.ARRIVED
        await db_session.flush()

        service = IncidentService(db_session)
        result = await service.handover(
            incident_id=incident.id,
            data=IncidentHandoverRequest(
                expected_state_version=incident.state_version,
                acknowledgement=True,
            ),
            actor=hospital_user,
        )

        assert result.handover_accounting_status == HandoverAccountingStatus.UNRECONCILED
        # No fake consumption: the count is untouched and the hold is not revived.
        assert await _free_count(db_session, facility, "CATH_LAB_SLOT") == free_before
        untouched = await db_session.get(Hold, hold.id)
        assert untouched.state == HoldState.EXPIRED

    @pytest.mark.asyncio
    async def test_same_destination_confirmation_does_not_bump_revision(
        self, db_session, incident_en_route, facility, crew_user
    ):
        """Confirming the already-selected destination is a no-op without bumping revision."""
        service = IncidentService(db_session)
        first = await service.confirm_destination(
            incident_en_route.id,
            IncidentDestinationRequest(
                facility_id=facility.id,
                expected_state_version=incident_en_route.state_version,
                expected_destination_revision=incident_en_route.destination_revision,
            ),
            crew_user,
            str(uuid4()),
        )
        rev = first.destination_revision
        ver = first.state_version
        same = await service.confirm_destination(
            incident_en_route.id,
            IncidentDestinationRequest(
                facility_id=facility.id,
                expected_state_version=ver,
                expected_destination_revision=rev,
            ),
            crew_user,
            str(uuid4()),
        )
        assert same.destination_revision == rev
        assert same.state_version == ver
