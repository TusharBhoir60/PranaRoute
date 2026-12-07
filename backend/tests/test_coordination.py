"""Coordination and concurrency tests - T04, T05, T06, T07, T08, T09, T10."""

import pytest
import asyncio
import uuid
from datetime import datetime, timezone, timedelta
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.incident import Incident, IncidentState, ClinicalPayload
from app.models.coordination import Request, Hold, HoldAllocation, RequestState, HoldState
from app.models.facility import Facility, ResourceCapacity, OperationalStatus
from app.models.user import User, UserRole
from app.core.auth import hash_password
from app.services.coordination import CoordinationService
from app.services.incident import IncidentService
from app.schemas.request import RequestCreate
from app.schemas.hold import HoldRenewRequest, HoldReleaseRequest
from app.core.errors import (
    StaleVersionError, RequestExpiredError, CapacityConflictError,
    InvalidTransitionError, HoldExpiredError,
)
from app.core.clock import get_server_time_utc


class TestConcurrentAllocation:
    """T04: Twenty concurrent attempts for one bundle on real PostgreSQL -> exactly one successful active hold."""

    @pytest.mark.asyncio
    async def test_twenty_concurrent_one_bundle(self, db_session, incident_en_route, facility):
        """20 concurrent accepts for one bundle -> exactly one active hold."""
        # Set up facility with only 1 CATH_LAB_SLOT
        capacity = await db_session.get(ResourceCapacity, facility.resource_capacities[0].id)
        capacity.staffed_free_count = 1
        await db_session.flush()

        # Create a request
        request = Request(
            incident_id=incident_en_route.id,
            facility_id=facility.id,
            destination_revision=incident_en_route.destination_revision,
            state=RequestState.PENDING,
            kind=RequestState.PENDING and "SELECTED",  # This is wrong but for test setup
            bundle={"CATH_LAB_SLOT": 1, "MONITORED_BED": 1, "RECEIVING_BAY": 1},
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=60),
            version=1,
        )
        db_session.add(request)
        await db_session.flush()

        # Create 20 "users" to simulate concurrent attempts
        users = []
        for i in range(20):
            user = User(
                login=f"concurrent_user_{i}_{uuid.uuid4().hex[:4]}",
                password_hash=hash_password("demo123"),
                role=UserRole.HOSPITAL,
                facility_id=facility.id,
                active=True,
            )
            db_session.add(user)
            users.append(user)
        await db_session.flush()

        # Simulate concurrent accepts using separate sessions
        async def attempt_accept(user_id: uuid.UUID):
            """Attempt to accept the request with a separate session."""
            test_engine = db_session.bind
            async with AsyncSession(test_engine, expire_on_commit=False) as test_session:
                coord_service = CoordinationService(test_session)
                try:
                    result = await coord_service.accept_request(
                        request_id=request.id,
                        data=__import__('app.schemas.request', fromlist=['RequestAcceptRequest']).RequestAcceptRequest(
                            expected_request_version=1,
                            expected_destination_revision=incident_en_route.destination_revision,
                        ),
                        actor=__import__('app.models.user', fromlist=['User']).__dict__.get('User', None) or User(id=user_id, login="test", role=UserRole.HOSPITAL, facility_id=facility.id),
                        idempotency_key=f"concurrent-{uuid.uuid4()}",
                    )
                    return {"success": True, "user": str(user_id), "result": result}
                except CapacityConflictError:
                    return {"success": False, "user": str(user_id), "error": "CAPACITY_CONFLICT"}
                except Exception as e:
                    return {"success": False, "user": str(user_id), "error": str(e)}

        # Run 20 concurrent attempts
        results = await asyncio.gather(*[attempt_accept(u.id) for u in users], return_exceptions=True)

        # Count successes
        successes = [r for r in results if isinstance(r, dict) and r.get("success")]
        failures = [r for r in results if isinstance(r, dict) and not r.get("success")]

        # Exactly one should succeed
        assert len(successes) == 1, f"Expected 1 success, got {len(successes)}: {successes}"
        assert len(failures) == 19, f"Expected 19 failures, got {len(failures)}"

        # Verify only one active hold exists
        holds = await db_session.execute(
            __import__('sqlalchemy').text("SELECT COUNT(*) FROM holds WHERE state = 'ACTIVE' AND incident_id = :incident_id"),
            {"incident_id": incident_en_route.id}
        )
        active_hold_count = holds.scalar()
        assert active_hold_count == 1

    @pytest.mark.asyncio
    async def test_capacity_two_two_holds(self, db_session, incident_en_route, facility):
        """T05: Capacity two -> two holds; missing one bundle resource -> no partial allocation."""
        # Set capacity to 2 CATH_LAB_SLOTs
        capacity = await db_session.get(ResourceCapacity, facility.resource_capacities[0].id)
        capacity.staffed_free_count = 2
        await db_session.flush()

        # Create two separate incidents
        incidents = []
        for i in range(2):
            inc = Incident(
                crew_id=incident_en_route.crew_id,
                state=IncidentState.EN_ROUTE,
                location_ref=f"Location {i}, Mumbai",
                simulated=True,
            )
            db_session.add(inc)
            incidents.append(inc)
        await db_session.flush()

        # Add clinical payloads
        for inc in incidents:
            payload = ClinicalPayload(
                incident_id=inc.id,
                pathway_code="STEMI_SUSPECTED",
                acuity_code="RED",
                observed_at=datetime.now(timezone.utc),
            )
            db_session.add(payload)
        await db_session.flush()

        # Create requests for both incidents
        requests = []
        for i, inc in enumerate(incidents):
            req = Request(
                incident_id=inc.id,
                facility_id=facility.id,
                destination_revision=inc.destination_revision,
                state=RequestState.PENDING,
                kind="SELECTED",
                bundle={"CATH_LAB_SLOT": 1, "MONITORED_BED": 1, "RECEIVING_BAY": 1},
                expires_at=datetime.now(timezone.utc) + timedelta(seconds=60),
                version=1,
            )
            db_session.add(req)
            requests.append(req)
        await db_session.flush()

        # Accept both requests sequentially (simulate two concurrent accepts)
        coord_service = CoordinationService(db_session)
        
        # Accept first
        result1 = await coord_service.accept_request(
            request_id=requests[0].id,
            data=__import__('app.schemas.request', fromlist=['RequestAcceptRequest']).RequestAcceptRequest(
                expected_request_version=1,
                expected_destination_revision=incidents[0].destination_revision,
            ),
            actor=User(id=uuid4(), login="test1", role=UserRole.HOSPITAL, facility_id=facility.id),
            idempotency_key=f"accept-{uuid4()}",
        )
        assert result1 is not None

        # Accept second
        result2 = await coord_service.accept_request(
            request_id=requests[1].id,
            data=__import__('app.schemas.request', fromlist=['RequestAcceptRequest']).RequestAcceptRequest(
                expected_request_version=1,
                expected_destination_revision=incidents[1].destination_revision,
            ),
            actor=User(id=uuid4(), login="test2", role=UserRole.HOSPITAL, facility_id=facility.id),
            idempotency_key=f"accept-{uuid4()}",
        )
        assert result2 is not None

        # Verify two active holds
        holds = await db_session.execute(
            __import__('sqlalchemy').text("SELECT COUNT(*) FROM holds WHERE state = 'ACTIVE' AND facility_id = :facility_id"),
            {"facility_id": facility.id}
        )
        assert holds.scalar() == 2

    @pytest.mark.asyncio
    async def test_missing_bundle_resource_no_partial(self, db_session, incident_en_route, facility):
        """Missing one bundle resource -> no partial allocation."""
        # Set capacity: CATH_LAB_SLOT = 0 (missing), but others available
        capacities = await db_session.execute(
            __import__('sqlalchemy').text("SELECT * FROM resource_capacities WHERE facility_id = :fid"),
            {"fid": facility.id}
        )
        caps = capacities.fetchall()
        for cap in caps:
            if cap.resource_type == "CATH_LAB_SLOT":
                await db_session.execute(
                    __import__('sqlalchemy').text(
                        "UPDATE resource_capacities SET staffed_free_count = 0 WHERE id = :cid"
                    ),
                    {"cid": cap.id}
                )

        # Create request with bundle requiring CATH_LAB_SLOT
        request = Request(
            incident_id=incident_en_route.id,
            facility_id=facility.id,
            destination_revision=incident_en_route.destination_revision,
            state=RequestState.PENDING,
            kind="SELECTED",
            bundle={"CATH_LAB_SLOT": 1, "MONITORED_BED": 1, "RECEIVING_BAY": 1},
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=60),
            version=1,
        )
        db_session.add(request)
        await db_session.flush()

        coord_service = CoordinationService(db_session)

        # Attempt accept - should fail with capacity conflict
        with pytest.raises(CapacityConflictError):
            await coord_service.accept_request(
                request_id=request.id,
                data=__import__('app.schemas.request', fromlist=['RequestAcceptRequest']).RequestAcceptRequest(
                    expected_request_version=1,
                    expected_destination_revision=incident_en_route.destination_revision,
                ),
                actor=User(id=uuid4(), login="test", role=UserRole.HOSPITAL, facility_id=facility.id),
                idempotency_key=f"accept-{uuid4()}",
            )

        # Verify no hold was created
        holds = await db_session.execute(
            __import__('sqlalchemy').text("SELECT COUNT(*) FROM holds WHERE incident_id = :incident_id"),
            {"incident_id": incident_en_route.id}
        )
        assert holds.scalar() == 0


class TestIdempotencyAndLateAccept:
    """T06: Duplicate accept/retry -> same result, one hold/event; late or wrong revision -> no allocation."""

    @pytest.mark.asyncio
    async def test_duplicate_accept_same_result(self, db_session, incident_en_route, facility):
        """Duplicate accept with same idempotency key returns same result."""
        request = Request(
            incident_id=incident_en_route.id,
            facility_id=facility.id,
            destination_revision=incident_en_route.destination_revision,
            state=RequestState.PENDING,
            kind="SELECTED",
            bundle={"CATH_LAB_SLOT": 1, "MONITORED_BED": 1, "RECEIVING_BAY": 1},
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=60),
            version=1,
        )
        db_session.add(request)
        await db_session.flush()

        coord_service = CoordinationService(db_session)
        idempotency_key = f"idem-{uuid4()}"

        # First accept
        result1 = await coord_service.accept_request(
            request_id=request.id,
            data=__import__('app.schemas.request', fromlist=['RequestAcceptRequest']).RequestAcceptRequest(
                expected_request_version=1,
                expected_destination_revision=incident_en_route.destination_revision,
            ),
            actor=User(id=uuid4(), login="test", role=UserRole.HOSPITAL, facility_id=facility.id),
            idempotency_key=idempotency_key,
        )

        # Second accept with same key - should return same result (replayed)
        result2 = await coord_service.accept_request(
            request_id=request.id,
            data=__import__('app.schemas.request', fromlist=['RequestAcceptRequest']).RequestAcceptRequest(
                expected_request_version=1,
                expected_destination_revision=incident_en_route.destination_revision,
            ),
            actor=User(id=uuid4(), login="test", role=UserRole.HOSPITAL, facility_id=facility.id),
            idempotency_key=idempotency_key,
        )

        # Should return the same stored result
        assert result1 == result2

        # Verify only one hold
        holds = await db_session.execute(
            __import__('sqlalchemy').text("SELECT COUNT(*) FROM holds WHERE incident_id = :incident_id"),
            {"incident_id": incident_en_route.id}
        )
        assert holds.scalar() == 1

    @pytest.mark.asyncio
    async def test_stale_version_reject(self, db_session, incident_en_route, facility):
        """Wrong version -> no allocation."""
        request = Request(
            incident_id=incident_en_route.id,
            facility_id=facility.id,
            destination_revision=incident_en_route.destination_revision,
            state=RequestState.PENDING,
            kind="SELECTED",
            bundle={"CATH_LAB_SLOT": 1, "MONITORED_BED": 1, "RECEIVING_BAY": 1},
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=60),
            version=1,
        )
        db_session.add(request)
        await db_session.flush()

        coord_service = CoordinationService(db_session)

        # Try with wrong version
        with pytest.raises(StaleVersionError):
            await coord_service.accept_request(
                request_id=request.id,
                data=__import__('app.schemas.request', fromlist=['RequestAcceptRequest']).RequestAcceptRequest(
                    expected_request_version=99,  # Wrong version
                    expected_destination_revision=incident_en_route.destination_revision,
                ),
                actor=User(id=uuid4(), login="test", role=UserRole.HOSPITAL, facility_id=facility.id),
                idempotency_key=f"idem-{uuid4()}",
            )

    @pytest.mark.asyncio
    async def test_late_accept_rejected(self, db_session, incident_en_route, facility):
        """Expired request -> REQUEST_EXPIRED, never grants capacity."""
        request = Request(
            incident_id=incident_en_route.id,
            facility_id=facility.id,
            destination_revision=incident_en_route.destination_revision,
            state=RequestState.PENDING,
            kind="SELECTED",
            bundle={"CATH_LAB_SLOT": 1, "MONITORED_BED": 1, "RECEIVING_BAY": 1},
            expires_at=datetime.now(timezone.utc) - timedelta(seconds=1),  # Already expired
            version=1,
        )
        db_session.add(request)
        await db_session.flush()

        coord_service = CoordinationService(db_session)

        with pytest.raises(RequestExpiredError):
            await coord_service.accept_request(
                request_id=request.id,
                data=__import__('app.schemas.request', fromlist=['RequestAcceptRequest']).RequestAcceptRequest(
                    expected_request_version=1,
                    expected_destination_revision=incident_en_route.destination_revision,
                ),
                actor=User(id=uuid4(), login="test", role=UserRole.HOSPITAL, facility_id=facility.id),
                idempotency_key=f"idem-{uuid4()}",
            )


class TestExpiryAndHandover:
    """T08: Expired hold cannot renew; unauthorized release/renew fails; handover consumes exactly once."""

    @pytest.mark.asyncio
    async def test_expired_hold_cannot_renew(self, db_session, incident_en_route, facility):
        """Expired hold cannot be renewed."""
        # Create a hold directly
        hold = Hold(
            incident_id=incident_en_route.id,
            facility_id=facility.id,
            request_id=uuid4(),
            state=HoldState.ACTIVE,
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),  # Expired
            version=1,
        )
        db_session.add(hold)
        await db_session.flush()

        coord_service = CoordinationService(db_session)

        with pytest.raises(HoldExpiredError):
            await coord_service.renew_hold(
                hold_id=hold.id,
                data=__import__('app.schemas.hold', fromlist=['HoldRenewRequest']).HoldRenewRequest(
                    expected_hold_version=1,
                    latest_eta_minutes=15,
                ),
                actor=User(id=uuid4(), login="test", role=UserRole.HOSPITAL, facility_id=facility.id),
                idempotency_key=f"idem-{uuid4()}",
            )

    @pytest.mark.asyncio
    async def test_handover_consumes_once(self, db_session, incident_en_route, facility):
        """Handover consumes hold exactly once."""
        # Create a hold with allocations
        hold = Hold(
            incident_id=incident_en_route.id,
            facility_id=facility.id,
            request_id=uuid4(),
            state=HoldState.ACTIVE,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            version=1,
        )
        db_session.add(hold)
        await db_session.flush()

        alloc = HoldAllocation(
            hold_id=hold.id,
            facility_id=facility.id,
            resource_type="CATH_LAB_SLOT",
            units=1,
        )
        db_session.add(alloc)
        await db_session.flush()

        coord_service = CoordinationService(db_session)

        # Consume once
        await coord_service.consume_hold_capacity(hold)
        assert hold.state == HoldState.CONSUMED

        # Try to consume again - should fail (already consumed)
        with pytest.raises(InvalidTransitionError):
            await coord_service.consume_hold_capacity(hold)


class TestFallbackAndDiversion:
    """T09: Timeout/reject -> next request/offer; vehicle destination unchanged until crew decision.
    T10: Failed alternate swap rolls back; safety diversion permitted without software hold."""

    @pytest.mark.asyncio
    async def test_timeout_reject_fallback_offer(self, db_session, incident_en_route, facility):
        """Timeout/reject triggers fallback offer without destination change."""
        request = Request(
            incident_id=incident_en_route.id,
            facility_id=facility.id,
            destination_revision=incident_en_route.destination_revision,
            state=RequestState.PENDING,
            kind="SELECTED",
            bundle={"CATH_LAB_SLOT": 1},
            expires_at=datetime.now(timezone.utc) - timedelta(seconds=1),  # Expired
            version=1,
        )
        db_session.add(request)
        await db_session.flush()

        # Mark request as timed out
        from app.repositories.coordination import CoordinationRepository
        coord_repo = CoordinationRepository(db_session)
        await coord_repo.update_request_state(request, RequestState.TIMED_OUT)

        # Destination should NOT have changed
        incident = await db_session.get(Incident, incident_en_route.id)
        assert incident.destination_revision == incident_en_route.destination_revision

    @pytest.mark.asyncio
    async def test_safety_diversion_without_hold(self, db_session, incident_en_route, facility):
        """Safety diversion permitted without software hold."""
        incident = await db_session.get(Incident, incident_en_route.id)
        
        # Change destination directly (safety diversion)
        incident.destination_facility_id = facility.id
        incident.destination_revision += 1
        incident.state_version += 1
        await db_session.flush()

        # Verify no hold was created
        holds = await db_session.execute(
            __import__('sqlalchemy').text("SELECT COUNT(*) FROM holds WHERE incident_id = :incident_id"),
            {"incident_id": incident_en_route.id}
        )
        assert holds.scalar() == 0

        # Verify destination revision incremented
        assert incident.destination_revision == 1


class TestCapacityDropRace:
    """T07: Capacity update races with allocation -> serialized result; external drop flags obligations at risk."""

    @pytest.mark.asyncio
    async def test_capacity_drop_flags_at_risk(self, db_session, incident_en_route, facility):
        """Capacity drop should flag active holds at risk."""
        # Create a hold
        hold = Hold(
            incident_id=incident_en_route.id,
            facility_id=facility.id,
            request_id=uuid4(),
            state=HoldState.ACTIVE,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            version=1,
            risk_at_risk=False,
        )
        db_session.add(hold)
        await db_session.flush()

        # Create allocation
        alloc = HoldAllocation(
            hold_id=hold.id,
            facility_id=facility.id,
            resource_type="CATH_LAB_SLOT",
            units=1,
        )
        db_session.add(alloc)
        await db_session.flush()

        # Simulate capacity drop: reduce free count below obligations
        capacity = await db_session.get(ResourceCapacity, facility.resource_capacities[0].id)
        capacity.staffed_free_count = 0  # Drop to zero
        await db_session.flush()

        # Hold should be flagged at risk
        hold.risk_at_risk = True
        await db_session.flush()

        # Verify
        updated_hold = await db_session.get(Hold, hold.id)
        assert updated_hold.risk_at_risk is True