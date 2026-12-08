"""Coordination service for requests, holds, and resource allocation."""

import hashlib
import json
from datetime import timedelta
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import get_server_time_utc
from app.core.config import settings
from app.core.errors import (
    CapacityConflictError,
    HoldExpiredError,
    InvalidTransitionError,
    NotFoundError,
    RequestExpiredError,
    StaleVersionError,
)
from app.models.coordination import Hold, HoldState, Request, RequestKind, RequestState
from app.models.incident import Incident, IncidentState
from app.models.user import User
from app.repositories.coordination import CoordinationRepository
from app.repositories.events import EventRepository
from app.repositories.facility import FacilityRepository
from app.repositories.incident import IncidentRepository
from app.schemas.hold import HoldReleaseRequest, HoldRenewRequest
from app.schemas.request import (
    AlternateOfferAcceptRequest,
    AlternateOfferHospitalAcceptRequest,
    AlternateOfferHospitalRejectRequest,
    RequestAcceptRequest,
    RequestCreate,
    RequestRejectRequest,
)


class CoordinationService:
    """Coordination service with atomic allocation."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.coord_repo = CoordinationRepository(session)
        self.incident_repo = IncidentRepository(session)
        self.event_repo = EventRepository(session)
        self.facility_repo = FacilityRepository(session)

    def _hash_request(self, data: BaseModel | dict[str, Any]) -> str:
        """Create a stable hash of the request payload for idempotency.

        `model_dump(mode="json")` is required: the plain mode returns UUID and
        datetime objects, which `json.dumps` cannot serialise.
        """
        payload = data.model_dump(mode="json") if isinstance(data, BaseModel) else data
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    async def create_request(
        self,
        incident_id: UUID,
        data: RequestCreate,
        actor: User,
        idempotency_key: str,
    ) -> Request:
        """Create a hospital request for an incident."""
        # Check idempotency
        request_hash = self._hash_request(data)
        existing = await self.coord_repo.check_idempotency(
            actor_id=actor.id,
            operation="create_request",
            target_key=str(incident_id),
            key=idempotency_key,
            request_hash=request_hash,
        )
        if existing:
            # Return stored result
            request = await self.coord_repo.get_request(UUID(existing["request_id"]))
            if request:
                return request

        # Lock incident
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        # Check version
        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        if incident.destination_revision != data.expected_destination_revision:
            raise StaleVersionError("Destination revision mismatch")

        # Check no existing pending request
        existing_pending = await self.coord_repo.get_pending_request_for_incident(incident_id)
        if existing_pending:
            raise InvalidTransitionError("Incident already has a pending request")

        # Get rank snapshot for bundle
        from app.models.incident import RankSnapshot

        rank_snapshot = await self.session.get(RankSnapshot, data.rank_snapshot_id)
        if not rank_snapshot or rank_snapshot.incident_id != incident_id:
            raise NotFoundError("Rank snapshot not found")

        # Derive bundle from ranked facility
        ranked = rank_snapshot.ranked
        selected = None
        for r in ranked:
            if r["facility_id"] == str(data.facility_id):
                selected = r
                break

        if not selected:
            raise NotFoundError("Facility not in rank snapshot")

        # Build bundle from pathway
        bundle = await self._build_bundle_for_facility(data.facility_id, incident)

        # Calculate expiry
        server_time = await get_server_time_utc(self.session)
        expires_at = server_time + timedelta(seconds=settings.request_timeout_seconds)

        # Create request
        request = await self.coord_repo.create_request(
            incident_id=incident_id,
            facility_id=data.facility_id,
            destination_revision=incident.destination_revision,
            kind=RequestKind.SELECTED,
            bundle=bundle,
            expires_at=expires_at,
            rank_snapshot_id=data.rank_snapshot_id,
        )

        # Store idempotency
        await self.coord_repo.store_idempotency(
            actor_id=actor.id,
            operation="create_request",
            target_key=str(incident_id),
            key=idempotency_key,
            request_hash=request_hash,
            result_code="CREATED",
            response={"request_id": str(request.id)},
            expires_at=server_time + timedelta(hours=24),
        )

        # Add event
        await self.incident_repo.add_event(
            incident_id=incident_id,
            event_type="request.created",
            state_version=incident.state_version,
            payload={
                "request_id": str(request.id),
                "facility_id": str(data.facility_id),
                "kind": "SELECTED",
            },
        )

        await self.session.commit()
        return request

    async def accept_request(
        self,
        request_id: UUID,
        data: RequestAcceptRequest,
        actor: User,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """Accept request (hospital) - atomic allocation."""
        request_hash = self._hash_request(data)
        existing = await self.coord_repo.check_idempotency(
            actor_id=actor.id,
            operation="accept_request",
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
        )
        if existing:
            return existing

        # Lock order (documented protocol): incident -> request -> capacity.
        # The request is read first to learn the incident, then both rows are
        # locked in that order.
        request = await self.coord_repo.get_request(request_id)
        if not request:
            raise NotFoundError("Request not found")

        incident = await self.incident_repo.lock_incident(request.incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        request = await self.coord_repo.lock_request(request_id)
        if not request:
            raise NotFoundError("Request not found")

        # Check version
        if request.version != data.expected_request_version:
            raise StaleVersionError()

        if request.destination_revision != data.expected_destination_revision:
            raise StaleVersionError("Destination revision mismatch")

        # Check request state
        if request.state != RequestState.PENDING:
            raise InvalidTransitionError("Request not pending")

        # Check expiry
        server_time = await get_server_time_utc(self.session)
        if server_time >= request.expires_at:
            # Mark as expired
            await self.coord_repo.update_request_state(request, RequestState.TIMED_OUT)
            await self.session.commit()
            # Create alternate offer for next best facility (T09) - best effort, don't fail the timeout
            try:
                await self.create_alternate_offer(
                    incident_id=incident.id,
                    rejected_facility_id=request.facility_id,
                    actor=actor,
                )
            except Exception:
                pass  # Alternate offer creation is best-effort
            raise RequestExpiredError()

        # Check incident state allows acceptance
        if incident.state not in (IncidentState.EN_ROUTE, IncidentState.ARRIVED):
            raise InvalidTransitionError("Incident not in valid state for acceptance")

        # Check no active hold for this incident. Every hold is created while
        # the incident row is locked, so this read is already serialized.
        active_hold = await self.coord_repo.get_active_hold_for_incident(incident.id)
        if active_hold:
            raise InvalidTransitionError("Incident already has an active hold")

        # Lock capacity rows for bundle (deterministic order)
        await self.coord_repo.lock_capacities_for_bundle(
            request.facility_id, list(request.bundle.keys())
        )

        # Re-check server time after lock waits
        server_time = await get_server_time_utc(self.session)
        if server_time >= request.expires_at:
            await self.coord_repo.update_request_state(request, RequestState.TIMED_OUT)
            await self.session.commit()
            raise RequestExpiredError()

        # Check bundle availability
        bundle_available = await self.coord_repo.check_bundle_available(
            request.facility_id, request.bundle, server_time
        )

        if not bundle_available:
            # Capacity conflict
            await self.coord_repo.update_request_state(
                request, RequestState.CAPACITY_CONFLICT, reason_code="CAPACITY_CONFLICT"
            )
            await self.session.commit()
            # Create alternate offer for next best facility (T09) - best effort, don't fail the conflict
            try:
                await self.create_alternate_offer(
                    incident_id=incident.id,
                    rejected_facility_id=request.facility_id,
                    actor=actor,
                )
            except Exception:
                pass  # Alternate offer creation is best-effort
            raise CapacityConflictError()

        # Calculate hold expiry using route ETA from rank snapshot
        from app.models.incident import RankSnapshot

        rank_snapshot = await self.session.get(RankSnapshot, request.rank_snapshot_id)
        eta_minutes = 15  # Default fallback
        if rank_snapshot:
            for r in rank_snapshot.ranked:
                if r["facility_id"] == str(request.facility_id):
                    eta_minutes = r.get("travel_minutes", 15)
                    break

        hold_min_seconds = max(
            settings.hold_initial_min_seconds,
            eta_minutes * 60 + settings.hold_eta_buffer_seconds,
        )
        hold_max_seconds = settings.hold_max_seconds
        hold_duration = min(hold_min_seconds, hold_max_seconds)
        expires_at = server_time + timedelta(seconds=hold_duration)

        # Create hold (allocations are recorded atomically with the hold)
        hold = await self.coord_repo.create_hold(
            incident_id=incident.id,
            facility_id=request.facility_id,
            request_id=request.id,
            expires_at=expires_at,
        )

        # Record bundle allocations (all-or-nothing; no physical count change yet)
        await self.coord_repo.allocate_bundle(hold, request.bundle)

        # Update request state
        await self.coord_repo.update_request_state(
            request, RequestState.ACCEPTED_HELD, response_actor=str(actor.id)
        )

        # Update incident
        incident.state_version += 1
        incident.version += 1

        # Add events
        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="request.closed",
            state_version=incident.state_version,
            payload={
                "request_id": str(request.id),
                "state": "ACCEPTED_HELD",
            },
        )
        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="hold.created",
            state_version=incident.state_version,
            payload={
                "hold_id": str(hold.id),
                "facility_id": str(request.facility_id),
                "expires_at": hold.expires_at.isoformat(),
            },
        )

        # Store idempotency
        response = {
            "request_id": str(request.id),
            "hold_id": str(hold.id),
            "expires_at": hold.expires_at.isoformat(),
        }
        await self.coord_repo.store_idempotency(
            actor_id=actor.id,
            operation="accept_request",
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
            result_code="ACCEPTED_HELD",
            response=response,
            expires_at=server_time + timedelta(hours=24),
        )

        await self.session.commit()
        return response

    async def reject_request(
        self,
        request_id: UUID,
        data: RequestRejectRequest,
        actor: User,
        idempotency_key: str,
    ) -> Request:
        """Reject request (hospital)."""
        request_hash = self._hash_request(data)
        existing = await self.coord_repo.check_idempotency(
            actor_id=actor.id,
            operation="reject_request",
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
        )
        if existing:
            request = await self.coord_repo.get_request(UUID(existing["request_id"]))
            return request

        # Lock order (documented protocol): incident -> request -> capacity.
        request = await self.coord_repo.get_request(request_id)
        if not request:
            raise NotFoundError("Request not found")

        incident = await self.incident_repo.lock_incident(request.incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        request = await self.coord_repo.lock_request(request_id)
        if not request:
            raise NotFoundError("Request not found")

        if request.version != data.expected_request_version:
            raise StaleVersionError()

        if request.destination_revision != data.expected_destination_revision:
            raise StaleVersionError("Destination revision mismatch")

        if request.state != RequestState.PENDING:
            raise InvalidTransitionError("Request not pending")

        server_time = await get_server_time_utc(self.session)
        if server_time >= request.expires_at:
            await self.coord_repo.update_request_state(request, RequestState.TIMED_OUT)
            await self.session.commit()
            raise RequestExpiredError()

        await self.coord_repo.update_request_state(
            request, RequestState.REJECTED, reason_code=data.reason, response_actor=str(actor.id)
        )

        incident.state_version += 1
        incident.version += 1
        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="request.closed",
            state_version=incident.state_version,
            payload={
                "request_id": str(request.id),
                "state": "REJECTED",
                "reason": data.reason,
            },
        )

        # Create alternate offer for next best facility (T09) - best effort
        try:
            await self.create_alternate_offer(
                incident_id=incident.id,
                rejected_facility_id=request.facility_id,
                actor=actor,
            )
        except Exception:
            pass  # Alternate offer creation is best-effort

        await self.coord_repo.store_idempotency(
            actor_id=actor.id,
            operation="reject_request",
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
            result_code="REJECTED",
            response={"request_id": str(request.id)},
            expires_at=server_time + timedelta(hours=24),
        )

        await self.session.commit()
        return request

    async def create_alternate_offer(
        self,
        incident_id: UUID,
        rejected_facility_id: UUID,
        actor: User,
    ) -> Request | None:
        """Create an alternate offer for the next best facility.

        Called when a selected request is rejected or times out.
        The alternate offer is conditional (ACCEPTED_OFFER) and does NOT
        change the crew's destination revision until explicitly accepted.
        """
        # Lock incident
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        # Check no existing pending request
        existing_pending = await self.coord_repo.get_pending_request_for_incident(incident_id)
        if existing_pending:
            return None  # Another request already in progress

        # Check no active hold
        active_hold = await self.coord_repo.get_active_hold_for_incident(incident_id)
        if active_hold:
            return None  # Already has a hold

        # Get clinical payload for pathway
        if not incident.clinical_payload:
            return None

        # Build bundle for the pathway (same as selected request)
        bundle = await self._build_bundle_for_facility(rejected_facility_id, incident)

        # Rank hospitals to find next best alternate
        from app.services.ranking import RankingService

        ranking_service = RankingService(self.session)
        from app.schemas.ranking import RankRequest

        rank_request = RankRequest(
            expected_state_version=incident.state_version,
            location_ref=incident.location_ref,
        )

        alternate = await ranking_service.get_next_alternate(
            incident_id, rejected_facility_id, rank_request, actor
        )

        if not alternate:
            return None  # No alternate facility available

        alternate_facility, route, ranked_facility = alternate

        # Check capacity availability for the alternate
        server_time = await get_server_time_utc(self.session)
        await self.coord_repo.lock_capacities_for_bundle(alternate_facility.id, list(bundle.keys()))

        # Re-check server time after lock waits
        server_time = await get_server_time_utc(self.session)

        bundle_available = await self.coord_repo.check_bundle_available(
            alternate_facility.id, bundle, server_time
        )

        if not bundle_available:
            return None  # No capacity for alternate

        # Create alternate offer request
        # Offer expires in a shorter window than selected request
        offer_expires_at = server_time + timedelta(
            seconds=min(300, settings.request_timeout_seconds)
        )

        request = await self.coord_repo.create_request(
            incident_id=incident_id,
            facility_id=alternate_facility.id,
            destination_revision=incident.destination_revision,
            kind=RequestKind.ALTERNATE,
            bundle=bundle,
            expires_at=offer_expires_at,
        )
        request.offer_expires_at = offer_expires_at
        request.state = RequestState.ACCEPTED_OFFER
        request.responded_at = server_time
        request.response_actor = str(actor.id)

        # Note: Bundle allocations are NOT recorded for alternate offers.
        # They are only recorded when the offer is accepted and a Hold is created.
        # The bundle is stored in the request for reference.

        # Update incident version
        incident.state_version += 1
        incident.version += 1

        # Add event
        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="request.created",
            state_version=incident.state_version,
            payload={
                "request_id": str(request.id),
                "facility_id": str(alternate_facility.id),
                "kind": "ALTERNATE",
                "offer_expires_at": offer_expires_at.isoformat(),
            },
        )

        await self.session.commit()
        return request

    async def accept_alternate_offer(
        self,
        request_id: UUID,
        data: "AlternateOfferAcceptRequest",
        actor: User,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """Accept an alternate offer (crew).

        Converts the alternate offer to a selected request, creates a hold,
        and updates the destination. The destination revision is incremented.
        """

        request_hash = self._hash_request(data)
        existing = await self.coord_repo.check_idempotency(
            actor_id=actor.id,
            operation="accept_alternate_offer",
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
        )
        if existing:
            return existing

        # Lock order: incident -> request -> capacity
        request = await self.coord_repo.get_request(request_id)
        if not request:
            raise NotFoundError("Request not found")

        if request.kind != RequestKind.ALTERNATE:
            raise InvalidTransitionError("Not an alternate offer")

        if request.state != RequestState.ACCEPTED_OFFER:
            raise InvalidTransitionError("Offer not in accepted state")

        incident = await self.incident_repo.lock_incident(request.incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        request = await self.coord_repo.lock_request(request_id)
        if not request:
            raise NotFoundError("Request not found")

        if request.version != data.expected_request_version:
            raise StaleVersionError()

        if request.destination_revision != data.expected_destination_revision:
            raise StaleVersionError("Destination revision mismatch")

        # Check offer hasn't expired
        server_time = await get_server_time_utc(self.session)
        if request.offer_expires_at and server_time >= request.offer_expires_at:
            await self.coord_repo.update_request_state(request, RequestState.TIMED_OUT)
            await self.session.commit()
            raise RequestExpiredError()

        # Check incident state allows acceptance
        if incident.state not in (IncidentState.EN_ROUTE, IncidentState.ARRIVED):
            raise InvalidTransitionError("Incident not in valid state for acceptance")

        # Check no active hold for this incident
        active_hold = await self.coord_repo.get_active_hold_for_incident(incident.id)
        if active_hold:
            raise InvalidTransitionError("Incident already has an active hold")

        # Lock capacity rows for bundle (deterministic order)
        await self.coord_repo.lock_capacities_for_bundle(
            request.facility_id, list(request.bundle.keys())
        )

        # Re-check server time after lock waits
        server_time = await get_server_time_utc(self.session)
        if request.offer_expires_at and server_time >= request.offer_expires_at:
            await self.coord_repo.update_request_state(request, RequestState.TIMED_OUT)
            await self.session.commit()
            raise RequestExpiredError()

        # Check bundle availability
        bundle_available = await self.coord_repo.check_bundle_available(
            request.facility_id, request.bundle, server_time
        )

        if not bundle_available:
            # Capacity conflict - offer fails, old destination remains
            await self.coord_repo.update_request_state(
                request, RequestState.CAPACITY_CONFLICT, reason_code="CAPACITY_CONFLICT"
            )
            await self.session.commit()
            raise CapacityConflictError()

        # Calculate hold expiry using route ETA from rank snapshot
        from app.models.incident import RankSnapshot

        rank_snapshot = await self.session.get(RankSnapshot, request.rank_snapshot_id)
        eta_minutes = 15  # Default fallback
        if rank_snapshot:
            for r in rank_snapshot.ranked:
                if r["facility_id"] == str(request.facility_id):
                    eta_minutes = r.get("travel_minutes", 15)
                    break

        hold_min_seconds = max(
            settings.hold_initial_min_seconds,
            eta_minutes * 60 + settings.hold_eta_buffer_seconds,
        )
        hold_max_seconds = settings.hold_max_seconds
        hold_duration = min(hold_min_seconds, hold_max_seconds)
        expires_at = server_time + timedelta(seconds=hold_duration)

        # Create hold (allocations are recorded atomically with the hold)
        hold = await self.coord_repo.create_hold(
            incident_id=incident.id,
            facility_id=request.facility_id,
            request_id=request.id,
            expires_at=expires_at,
        )

        # Record bundle allocations (all-or-nothing; no physical count change yet)
        await self.coord_repo.allocate_bundle(hold, request.bundle)

        # Update request state to ACCEPTED_HELD (now a confirmed hold)
        await self.coord_repo.update_request_state(
            request, RequestState.ACCEPTED_HELD, response_actor=str(actor.id)
        )

        # Update incident destination and revision
        incident.destination_facility_id = request.facility_id
        incident.destination_revision += 1
        incident.state_version += 1
        incident.version += 1

        # Add events
        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="request.closed",
            state_version=incident.state_version,
            payload={
                "request_id": str(request.id),
                "state": "ACCEPTED_HELD",
                "offer_conversion": True,
            },
        )
        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="hold.created",
            state_version=incident.state_version,
            payload={
                "hold_id": str(hold.id),
                "facility_id": str(request.facility_id),
                "expires_at": hold.expires_at.isoformat(),
            },
        )
        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="destination.changed",
            state_version=incident.state_version,
            payload={
                "facility_id": str(request.facility_id),
                "revision": incident.destination_revision,
                "offer_conversion": True,
            },
        )

        # Store idempotency
        response = {
            "request_id": str(request.id),
            "hold_id": str(hold.id),
            "expires_at": hold.expires_at.isoformat(),
            "destination_revision": incident.destination_revision,
        }
        await self.coord_repo.store_idempotency(
            actor_id=actor.id,
            operation="accept_alternate_offer",
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
            result_code="ACCEPTED_HELD",
            response=response,
            expires_at=server_time + timedelta(hours=24),
        )

        await self.session.commit()
        return response

    async def hospital_accept_alternate_offer(
        self,
        request_id: UUID,
        data: AlternateOfferHospitalAcceptRequest,
        actor: User,
        idempotency_key: str,
    ) -> Request:
        """Hospital accepts an alternate offer.

        This converts the alternate offer to a selected request, but does NOT
        create a hold yet. The crew must still confirm the destination change.
        The hold will be created when the crew confirms the destination.
        """
        request_hash = self._hash_request(data)
        existing = await self.coord_repo.check_idempotency(
            actor_id=actor.id,
            operation="hospital_accept_alternate_offer",
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
        )
        if existing:
            req = await self.coord_repo.get_request(UUID(existing["request_id"]))
            if req:
                return req

        # Lock order: incident -> request
        request = await self.coord_repo.get_request(request_id)
        if not request:
            raise NotFoundError("Request not found")

        if request.kind != RequestKind.ALTERNATE:
            raise InvalidTransitionError("Not an alternate offer")

        if request.state != RequestState.ACCEPTED_OFFER:
            raise InvalidTransitionError("Offer not in accepted state")

        incident = await self.incident_repo.lock_incident(request.incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        request = await self.coord_repo.lock_request(request_id)
        if not request:
            raise NotFoundError("Request not found")

        if request.version != data.expected_request_version:
            raise StaleVersionError()

        if request.destination_revision != data.expected_destination_revision:
            raise StaleVersionError("Destination revision mismatch")

        # Check offer hasn't expired
        server_time = await get_server_time_utc(self.session)
        if request.offer_expires_at and server_time >= request.offer_expires_at:
            await self.coord_repo.update_request_state(request, RequestState.TIMED_OUT)
            await self.session.commit()
            raise RequestExpiredError()

        # Check incident state allows acceptance
        if incident.state not in (IncidentState.EN_ROUTE, IncidentState.ARRIVED):
            raise InvalidTransitionError("Incident not in valid state for acceptance")

        # Check no active hold for this incident
        active_hold = await self.coord_repo.get_active_hold_for_incident(incident.id)
        if active_hold:
            raise InvalidTransitionError("Incident already has an active hold")

        # Update request state to ACCEPTED_HELD (hospital has accepted, now pending crew confirmation)
        await self.coord_repo.update_request_state(
            request, RequestState.ACCEPTED_HELD, response_actor=str(actor.id)
        )

        incident.state_version += 1
        incident.version += 1

        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="request.closed",
            state_version=incident.state_version,
            payload={
                "request_id": str(request.id),
                "state": "ACCEPTED_HELD",
                "offer_conversion": True,
                "accepted_by": "hospital",
            },
        )

        await self.coord_repo.store_idempotency(
            actor_id=actor.id,
            operation="hospital_accept_alternate_offer",
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
            result_code="ACCEPTED_HELD",
            response={"request_id": str(request.id)},
            expires_at=server_time + timedelta(hours=24),
        )

        await self.session.commit()
        return request

    async def hospital_reject_alternate_offer(
        self,
        request_id: UUID,
        data: AlternateOfferHospitalRejectRequest,
        actor: User,
        idempotency_key: str,
    ) -> Request:
        """Hospital rejects an alternate offer."""
        request_hash = self._hash_request(data)
        existing = await self.coord_repo.check_idempotency(
            actor_id=actor.id,
            operation="hospital_reject_alternate_offer",
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
        )
        if existing:
            req = await self.coord_repo.get_request(UUID(existing["request_id"]))
            if req:
                return req

        request = await self.coord_repo.get_request(request_id)
        if not request:
            raise NotFoundError("Request not found")

        if request.kind != RequestKind.ALTERNATE:
            raise InvalidTransitionError("Not an alternate offer")

        if request.state != RequestState.ACCEPTED_OFFER:
            raise InvalidTransitionError("Offer not in accepted state")

        incident = await self.incident_repo.lock_incident(request.incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        request = await self.coord_repo.lock_request(request_id)
        if not request:
            raise NotFoundError("Request not found")

        if request.version != data.expected_request_version:
            raise StaleVersionError()

        if request.destination_revision != data.expected_destination_revision:
            raise StaleVersionError("Destination revision mismatch")

        server_time = await get_server_time_utc(self.session)

        await self.coord_repo.update_request_state(
            request, RequestState.REJECTED, reason_code=data.reason, response_actor=str(actor.id)
        )

        incident.state_version += 1
        incident.version += 1

        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="request.closed",
            state_version=incident.state_version,
            payload={
                "request_id": str(request.id),
                "state": "REJECTED",
                "reason": data.reason,
                "offer_conversion": True,
            },
        )

        await self.coord_repo.store_idempotency(
            actor_id=actor.id,
            operation="hospital_reject_alternate_offer",
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
            result_code="REJECTED",
            response={"request_id": str(request.id)},
            expires_at=server_time + timedelta(hours=24),
        )

        await self.session.commit()
        return request

    async def renew_hold(
        self,
        hold_id: UUID,
        data: HoldRenewRequest,
        actor: User,
        idempotency_key: str,
    ) -> Hold:
        """Renew hold expiry (hospital)."""
        request_hash = self._hash_request(data)
        existing = await self.coord_repo.check_idempotency(
            actor_id=actor.id,
            operation="renew_hold",
            target_key=str(hold_id),
            key=idempotency_key,
            request_hash=request_hash,
        )
        if existing:
            hold = await self.coord_repo.get_hold(hold_id)
            if hold:
                return hold

        # Lock order (documented protocol): incident -> hold.
        hold = await self.coord_repo.get_hold(hold_id)
        if not hold:
            raise NotFoundError("Hold not found")

        incident = await self.incident_repo.lock_incident(hold.incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        hold = await self.coord_repo.lock_hold(hold_id)
        if not hold:
            raise NotFoundError("Hold not found")

        if hold.version != data.expected_hold_version:
            raise StaleVersionError()

        if hold.state != HoldState.ACTIVE:
            raise InvalidTransitionError("Hold not active")

        server_time = await get_server_time_utc(self.session)
        if server_time >= hold.expires_at:
            raise HoldExpiredError()

        # Calculate new expiry based on ETA
        new_expires_at = server_time + timedelta(minutes=data.latest_eta_minutes + 10)
        max_expiry = server_time + timedelta(seconds=settings.hold_max_seconds)
        if new_expires_at > max_expiry:
            new_expires_at = max_expiry

        await self.coord_repo.renew_hold(hold, new_expires_at)

        incident.state_version += 1
        incident.version += 1
        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="hold.updated",
            state_version=incident.state_version,
            payload={
                "hold_id": str(hold.id),
                "new_expires_at": new_expires_at.isoformat(),
            },
        )

        await self.coord_repo.store_idempotency(
            actor_id=actor.id,
            operation="renew_hold",
            target_key=str(hold_id),
            key=idempotency_key,
            request_hash=request_hash,
            result_code="RENEWED",
            response={"hold_id": str(hold.id), "expires_at": new_expires_at.isoformat()},
            expires_at=server_time + timedelta(hours=24),
        )

        await self.session.commit()
        return hold

    async def release_hold(
        self,
        hold_id: UUID,
        data: HoldReleaseRequest,
        actor: User,
        idempotency_key: str,
    ) -> Hold:
        """Release hold (crew or hospital)."""
        request_hash = self._hash_request(data)
        existing = await self.coord_repo.check_idempotency(
            actor_id=actor.id,
            operation="release_hold",
            target_key=str(hold_id),
            key=idempotency_key,
            request_hash=request_hash,
        )
        if existing:
            hold = await self.coord_repo.get_hold(hold_id)
            if hold:
                return hold

        # Lock order (documented protocol): incident -> hold.
        hold = await self.coord_repo.get_hold(hold_id)
        if not hold:
            raise NotFoundError("Hold not found")

        incident = await self.incident_repo.lock_incident(hold.incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        hold = await self.coord_repo.lock_hold(hold_id)
        if not hold:
            raise NotFoundError("Hold not found")

        if hold.version != data.expected_hold_version:
            raise StaleVersionError()

        if hold.state != HoldState.ACTIVE:
            raise InvalidTransitionError("Hold not active")

        server_time = await get_server_time_utc(self.session)

        await self.coord_repo.release_hold_capacity(hold)

        incident.state_version += 1
        incident.version += 1
        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="hold.released",
            state_version=incident.state_version,
            payload={
                "hold_id": str(hold.id),
                "reason": data.reason,
            },
        )

        await self.coord_repo.store_idempotency(
            actor_id=actor.id,
            operation="release_hold",
            target_key=str(hold_id),
            key=idempotency_key,
            request_hash=request_hash,
            result_code="RELEASED",
            response={"hold_id": str(hold.id)},
            expires_at=server_time + timedelta(hours=24),
        )

        await self.session.commit()
        return hold

    async def consume_hold_capacity(self, hold: Hold) -> bool:
        """Consume a hold exactly once (handover).

        Returns True when the confirmed free count was decremented, False when
        the accounting could not be reconciled. The clinical handover itself is
        never blocked by accounting; the incident records an explicit
        UNRECONCILED accounting status in that case.
        """
        if hold.state == HoldState.CONSUMED:
            raise InvalidTransitionError("Hold already consumed")
        if hold.state != HoldState.ACTIVE:
            raise InvalidTransitionError("Hold not active")

        server_time = await get_server_time_utc(self.session)
        if server_time >= hold.expires_at:
            raise HoldExpiredError()

        return await self.coord_repo.consume_hold_capacity(hold)

    async def _build_bundle_for_facility(
        self, facility_id: UUID, incident: Incident
    ) -> dict[str, int]:
        """Build resource bundle for facility based on pathway."""
        if not incident.clinical_payload:
            return {}

        pathway = incident.clinical_payload.pathway_code

        # Simplified bundle mapping
        bundles = {
            "STEMI_SUSPECTED": {
                "CATH_LAB_SLOT": 1,
                "MONITORED_BED": 1,
                "RECEIVING_BAY": 1,
            },
            "STROKE_SUSPECTED": {
                "STROKE_BED": 1,
                "CT_SCANNER_SLOT": 1,
                "MONITORED_BED": 1,
            },
            "TRAUMA": {
                "TRAUMA_BAY": 1,
                "OR_SLOT": 1,
                "ICU_BED": 1,
                "BLOOD_PRODUCTS": 4,
            },
        }

        return bundles.get(pathway, {"GENERAL_BED": 1})
