"""Coordination service for requests, holds, and resource allocation."""

import hashlib
import json
from datetime import timedelta
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import get_server_time_utc
from app.core.config import settings
from app.core.errors import (
    CapacityConflictError,
    HoldExpiredError,
    InvalidInputError,
    InvalidTransitionError,
    NotFoundError,
    RequestExpiredError,
    StaleVersionError,
)
from app.models.coordination import Hold, HoldState, Request, RequestKind, RequestState
from app.models.incident import Incident, IncidentState, RankSnapshot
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

    @staticmethod
    def hash_request(data: BaseModel | dict[str, Any]) -> str:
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

        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        request_hash = self.hash_request(data)
        existing = await self.coord_repo.check_idempotency(
            actor_id=actor.id,
            operation="create_request",
            target_key=str(incident_id),
            key=idempotency_key,
            request_hash=request_hash,
        )
        if existing:
            return await self.coord_repo.get_request(UUID(existing["request_id"]))

        # Check version
        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        if incident.destination_revision != data.expected_destination_revision:
            raise StaleVersionError("Destination revision mismatch")

        if incident.destination_facility_id != data.facility_id:
            raise InvalidTransitionError("Request must match the selected destination")
        if incident.state not in (IncidentState.CREATED, IncidentState.EN_ROUTE):
            raise InvalidTransitionError("Cannot request resources in current state")

        server_time = await get_server_time_utc(self.session)
        pending = await self.coord_repo.get_pending_request_for_incident(incident_id)
        if pending and pending.expires_at > server_time:
            raise InvalidTransitionError("Incident already has a pending request")
        if pending:
            await self._close_request(incident, pending, RequestState.TIMED_OUT)

        rank_snapshot = await self.session.get(RankSnapshot, data.rank_snapshot_id)
        if not rank_snapshot or rank_snapshot.incident_id != incident_id:
            raise NotFoundError("Rank snapshot not found")
        if rank_snapshot.destination_revision not in (
            incident.destination_revision,
            incident.destination_revision - 1,
        ):
            raise StaleVersionError("Rank snapshot is from an obsolete destination")
        self._hold_duration(rank_snapshot, data.facility_id)

        bundle = self._resource_bundle(incident)
        if not bundle:
            raise InvalidTransitionError("No resource bundle for this pathway")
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
        request, incident = await self._lock_request_and_incident(request_id)
        request_hash = self.hash_request(data)
        existing = await self.coord_repo.check_idempotency(
            actor_id=actor.id,
            operation="accept_request",
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
        )
        if existing:
            return existing

        if (
            request.kind != RequestKind.SELECTED
            or request.facility_id != incident.destination_facility_id
        ):
            raise InvalidTransitionError("Only the current selected request can create a hold")

        # Check version
        if request.version != data.expected_request_version:
            raise StaleVersionError()

        if (
            request.destination_revision != data.expected_destination_revision
            or request.destination_revision != incident.destination_revision
        ):
            raise StaleVersionError("Destination revision mismatch")

        # Check request state
        if request.state != RequestState.PENDING:
            raise InvalidTransitionError("Request not pending")
        if request.bundle != self._resource_bundle(incident):
            raise InvalidTransitionError("Request resource bundle is obsolete")

        if incident.state not in (IncidentState.EN_ROUTE, IncidentState.ARRIVED):
            raise InvalidTransitionError("Incident not in valid state for acceptance")

        server_time = await get_server_time_utc(self.session)
        if server_time >= request.expires_at:
            await self._close_request(incident, request, RequestState.TIMED_OUT, advance=True)
            await self.session.commit()
            raise RequestExpiredError()

        hold = await self._clear_expired_hold(incident)
        if hold:
            raise InvalidTransitionError("Incident already has an active hold")

        rank_snapshot = (
            await self.session.get(RankSnapshot, request.rank_snapshot_id)
            if request.rank_snapshot_id
            else None
        )
        hold_duration = self._hold_duration(rank_snapshot, request.facility_id)
        await self.coord_repo.lock_capacities_for_bundle(request.facility_id, list(request.bundle))

        # Capture server time after blocking capacity locks; through commit, the incident remains locked.
        server_time = await get_server_time_utc(self.session)
        if server_time >= request.expires_at:
            await self._close_request(incident, request, RequestState.TIMED_OUT, advance=True)
            await self.session.commit()
            raise RequestExpiredError()

        if not await self.coord_repo.check_bundle_available(
            request.facility_id, request.bundle, server_time
        ):
            await self._close_request(
                incident, request, RequestState.CAPACITY_CONFLICT, advance=True
            )
            await self.session.commit()
            raise CapacityConflictError()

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
        data: RequestRejectRequest | AlternateOfferHospitalRejectRequest,
        actor: User,
        idempotency_key: str,
        *,
        expected_kind: RequestKind = RequestKind.SELECTED,
    ) -> Request:
        request, incident = await self._lock_request_and_incident(request_id)
        request_hash = self.hash_request(data)
        operation = f"reject_{expected_kind.value.lower()}_request"
        existing = await self.coord_repo.check_idempotency(
            actor_id=actor.id,
            operation=operation,
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
        )
        if existing:
            return request
        if request.kind != expected_kind or request.state != RequestState.PENDING:
            raise InvalidTransitionError("Request not pending in this queue")
        if request.version != data.expected_request_version or (
            request.destination_revision != data.expected_destination_revision
            or request.destination_revision != incident.destination_revision
        ):
            raise StaleVersionError()
        server_time = await get_server_time_utc(self.session)
        if server_time >= request.expires_at:
            await self._close_request(incident, request, RequestState.TIMED_OUT, advance=True)
            await self.session.commit()
            raise RequestExpiredError()

        await self._close_request(
            incident, request, RequestState.REJECTED, reason=data.reason, actor=actor, advance=True
        )
        await self.coord_repo.store_idempotency(
            actor_id=actor.id,
            operation=operation,
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
            result_code="REJECTED",
            response={"request_id": str(request_id)},
            expires_at=server_time + timedelta(hours=24),
        )
        await self.session.commit()
        return request

    async def _close_request(
        self,
        incident: Incident,
        request: Request,
        state: RequestState,
        *,
        reason: str | None = None,
        actor: User | None = None,
        advance: bool = False,
    ) -> None:
        await self.coord_repo.update_request_state(
            request,
            state,
            reason_code=reason or state.value,
            response_actor=str(actor.id) if actor else None,
        )
        incident.state_version += 1
        incident.version += 1
        await self.incident_repo.add_event(
            incident.id,
            "request.closed",
            incident.state_version,
            {"request_id": str(request.id), "state": state.value},
        )
        if advance:
            await self.create_alternate_offer(incident)

    async def create_alternate_offer(self, incident: Incident) -> Request | None:
        """Ask an untried facility; only its reply can create a conditional offer."""
        if incident.state not in (IncidentState.CREATED, IncidentState.EN_ROUTE):
            return None
        if await self.coord_repo.get_pending_request_for_incident(incident.id):
            return None
        if not incident.clinical_payload:
            return None

        from app.schemas.ranking import RankRequest
        from app.services.ranking import RankingService

        bundle = self._resource_bundle(incident)
        if not bundle:
            return None
        attempted = set(
            await self.session.scalars(
                select(Request.facility_id).where(
                    Request.incident_id == incident.id,
                    Request.destination_revision == incident.destination_revision,
                )
            )
        )
        attempted.add(incident.destination_facility_id)
        server_time = await get_server_time_utc(self.session)

        ranking = await RankingService(self.session).rank_hospitals(
            incident.id,
            RankRequest(
                expected_state_version=incident.state_version, location_ref=incident.location_ref
            ),
            commit=False,
        )
        alternate = None
        for candidate in ranking.ranked:
            if candidate.facility_id in attempted:
                continue
            if (
                candidate.travel_minutes * 60 + settings.hold_eta_buffer_seconds
                > settings.hold_max_seconds
            ):
                continue
            if await self.coord_repo.check_bundle_available(
                candidate.facility_id, bundle, server_time
            ):
                alternate = candidate
                break

        if not alternate:
            await self.incident_repo.add_event(
                incident.id,
                "coordination.manual_required",
                incident.state_version,
                {},
            )
            return None

        request = await self.coord_repo.create_request(
            incident_id=incident.id,
            facility_id=alternate.facility_id,
            destination_revision=incident.destination_revision,
            kind=RequestKind.ALTERNATE,
            bundle=bundle,
            expires_at=server_time + timedelta(seconds=settings.request_timeout_seconds),
            rank_snapshot_id=ranking.rank_snapshot_id,
        )
        await self.incident_repo.add_event(
            incident.id,
            "request.created",
            incident.state_version,
            {
                "request_id": str(request.id),
                "facility_id": str(request.facility_id),
                "kind": request.kind.value,
            },
        )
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

        request, incident = await self._lock_request_and_incident(request_id)
        request_hash = self.hash_request(data)
        existing = await self.coord_repo.check_idempotency(
            actor_id=actor.id,
            operation="accept_alternate_offer",
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
        )
        if existing:
            return existing
        if request.kind != RequestKind.ALTERNATE or request.state != RequestState.ACCEPTED_OFFER:
            raise InvalidTransitionError("The alternate hospital has not confirmed this offer")
        if request.bundle != self._resource_bundle(incident):
            raise InvalidTransitionError("Request resource bundle is obsolete")
        if request.version != data.expected_request_version or (
            request.destination_revision != data.expected_destination_revision
            or request.destination_revision != incident.destination_revision
        ):
            raise StaleVersionError()
        if incident.state != IncidentState.EN_ROUTE:
            raise InvalidTransitionError("Incident not in valid state for alternate conversion")
        if await self._clear_expired_hold(incident):
            raise InvalidTransitionError("Incident already has an active hold")

        rank_snapshot = (
            await self.session.get(RankSnapshot, request.rank_snapshot_id)
            if request.rank_snapshot_id
            else None
        )
        hold_duration = self._hold_duration(rank_snapshot, request.facility_id)
        await self.coord_repo.lock_capacities_for_bundle(request.facility_id, list(request.bundle))
        server_time = await get_server_time_utc(self.session)
        if not request.offer_expires_at or server_time >= request.offer_expires_at:
            await self._close_request(incident, request, RequestState.TIMED_OUT, advance=True)
            await self.session.commit()
            raise RequestExpiredError()
        if not await self.coord_repo.check_bundle_available(
            request.facility_id, request.bundle, server_time
        ):
            await self._close_request(
                incident, request, RequestState.CAPACITY_CONFLICT, advance=True
            )
            await self.session.commit()
            raise CapacityConflictError()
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

        incident.destination_facility_id = request.facility_id
        incident.destination_revision += 1
        request.kind = RequestKind.SELECTED
        request.destination_revision = incident.destination_revision
        await self.coord_repo.update_request_state(
            request, RequestState.ACCEPTED_HELD, response_actor=str(actor.id)
        )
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
        """Mark a pending alternate as a conditional offer without allocating."""
        request, incident = await self._lock_request_and_incident(request_id)
        request_hash = self.hash_request(data)
        existing = await self.coord_repo.check_idempotency(
            actor_id=actor.id,
            operation="hospital_accept_alternate_offer",
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
        )
        if existing:
            return request
        if request.kind != RequestKind.ALTERNATE or request.state != RequestState.PENDING:
            raise InvalidTransitionError("Alternate request is not pending")
        if request.version != data.expected_request_version or (
            request.destination_revision != data.expected_destination_revision
            or request.destination_revision != incident.destination_revision
        ):
            raise StaleVersionError()
        if incident.state not in (IncidentState.CREATED, IncidentState.EN_ROUTE):
            raise InvalidTransitionError("Incident not in valid state for an offer")

        server_time = await get_server_time_utc(self.session)
        if server_time >= request.expires_at:
            await self._close_request(incident, request, RequestState.TIMED_OUT, advance=True)
            await self.session.commit()
            raise RequestExpiredError()
        request.offer_expires_at = server_time + timedelta(seconds=settings.request_timeout_seconds)
        await self._close_request(incident, request, RequestState.ACCEPTED_OFFER, actor=actor)
        await self.coord_repo.store_idempotency(
            actor_id=actor.id,
            operation="hospital_accept_alternate_offer",
            target_key=str(request_id),
            key=idempotency_key,
            request_hash=request_hash,
            result_code="ACCEPTED_OFFER",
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
        return await self.reject_request(
            request_id,
            data,
            actor,
            idempotency_key,
            expected_kind=RequestKind.ALTERNATE,
        )

    async def expire_request(self, request_id: UUID) -> None:
        request, incident = await self._lock_request_and_incident(request_id)
        deadline = (
            request.offer_expires_at
            if request.state == RequestState.ACCEPTED_OFFER
            else request.expires_at
        )
        if request.state not in (RequestState.PENDING, RequestState.ACCEPTED_OFFER) or (
            not deadline or deadline > await get_server_time_utc(self.session)
        ):
            return
        await self._close_request(
            incident,
            request,
            RequestState.TIMED_OUT,
            advance=request.destination_revision == incident.destination_revision,
        )
        await self.session.commit()

    async def expire_hold(self, hold_id: UUID, incident_id: UUID) -> None:
        incident = await self.incident_repo.lock_incident(incident_id)
        if incident:
            await self._clear_expired_hold(incident, hold_id=hold_id)
            await self.session.commit()

    async def _clear_expired_hold(
        self, incident: Incident, *, hold_id: UUID | None = None
    ) -> Hold | None:
        hold = await self.coord_repo.get_active_hold_for_incident(incident.id)
        if not hold or (hold_id and hold.id != hold_id):
            return None
        if hold.expires_at > await get_server_time_utc(self.session):
            return hold
        await self.coord_repo.end_hold(hold, HoldState.EXPIRED)
        incident.state_version += 1
        incident.version += 1
        await self.incident_repo.add_event(
            incident.id, "hold.expired", incident.state_version, {"hold_id": str(hold.id)}
        )
        return None

    async def _lock_request_and_incident(self, request_id: UUID) -> tuple[Request, Incident]:
        request = await self.coord_repo.get_request(request_id)
        if not request:
            raise NotFoundError("Request not found")
        incident = await self.incident_repo.lock_incident(request.incident_id)
        if not incident:
            raise NotFoundError("Incident not found")
        request = await self.coord_repo.lock_request(request_id)
        if not request:
            raise NotFoundError("Request not found")
        return request, incident

    @staticmethod
    def _hold_duration(snapshot: RankSnapshot | None, facility_id: UUID) -> int:
        if not snapshot:
            raise InvalidInputError("Route ETA unavailable; use manual coordination")
        eta = next(
            (
                candidate.get("travel_minutes")
                for candidate in snapshot.ranked
                if candidate["facility_id"] == str(facility_id)
            ),
            None,
        )
        if not isinstance(eta, int) or isinstance(eta, bool) or eta <= 0:
            raise InvalidInputError("Route ETA unavailable; use manual coordination")
        duration = max(
            settings.hold_initial_min_seconds, eta * 60 + settings.hold_eta_buffer_seconds
        )
        if duration > settings.hold_max_seconds:
            raise InvalidInputError(
                "Route exceeds the configured hold window; use manual coordination"
            )
        return duration

    async def renew_hold(
        self,
        hold_id: UUID,
        data: HoldRenewRequest,
        actor: User,
        idempotency_key: str,
    ) -> Hold:
        """Renew hold expiry (hospital)."""
        request_hash = self.hash_request(data)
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

        await self.coord_repo.lock_hold_capacities(hold)
        server_time = await get_server_time_utc(self.session)
        if server_time >= hold.expires_at:
            raise HoldExpiredError()

        duration = data.latest_eta_minutes * 60 + settings.hold_eta_buffer_seconds
        if duration > settings.hold_max_seconds:
            raise InvalidInputError("Route exceeds the configured hold window")
        new_expires_at = max(hold.expires_at, server_time + timedelta(seconds=duration))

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
        request_hash = self.hash_request(data)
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

        await self.coord_repo.lock_hold_capacities(hold)
        server_time = await get_server_time_utc(self.session)

        await self.coord_repo.release_hold_capacity(hold)

        incident.state_version += 1
        incident.version += 1
        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type=f"hold.{hold.state.value.lower()}",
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

    @staticmethod
    def _resource_bundle(incident: Incident) -> dict[str, int]:
        """Return the configured synthetic bundle for the confirmed pathway."""
        if (
            not incident.clinical_payload
            or incident.clinical_payload.pathway_code != "STEMI_SUSPECTED"
        ):
            return {}
        return {"CATH_LAB_SLOT": 1, "MONITORED_BED": 1, "RECEIVING_BAY": 1}
