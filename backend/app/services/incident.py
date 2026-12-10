"""Incident service."""

from datetime import timedelta
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import get_server_time_utc
from app.core.config import settings
from app.core.errors import (
    ForbiddenError,
    InvalidInputError,
    InvalidTransitionError,
    NotFoundError,
    RateLimitedError,
    StaleVersionError,
)
from app.models.coordination import HoldState, Request
from app.models.events import Audit
from app.models.facility import Facility
from app.models.incident import (
    ClinicalPayload,
    HandoverAccountingStatus,
    Incident,
    IncidentState,
)
from app.models.user import Crew, DemoWorkspace, User, UserRole
from app.repositories.coordination import CoordinationRepository
from app.repositories.incident import IncidentRepository
from app.schemas.incident import (
    IncidentArriveRequest,
    IncidentCancelRequest,
    IncidentCreate,
    IncidentDestinationRequest,
    IncidentDiversionRequest,
    IncidentEnRouteRequest,
    IncidentHandoverRequest,
    IncidentIntakeRequest,
    IncidentVitalsRequest,
)
from app.schemas.request import AlternateOfferAcceptRequest
from app.services.coordination import CoordinationService


class IncidentService:
    """Incident management service."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.incident_repo = IncidentRepository(session)
        self.coord_repo = CoordinationRepository(session)

    async def create_incident(
        self, data: IncidentCreate, actor: User, idempotency_key: str
    ) -> Incident:
        """Create exactly one incident for a crew command."""
        workspace: DemoWorkspace | None = None
        if actor.workspace_id is not None:
            # Lock DemoWorkspace before Crew/Incident to serialize per-workspace incident caps.
            workspace = await self.session.scalar(
                select(DemoWorkspace)
                .where(DemoWorkspace.id == actor.workspace_id)
                .with_for_update()
            )
            server_time = await get_server_time_utc(self.session)
            if not workspace or not workspace.active or workspace.expires_at <= server_time:
                raise ForbiddenError("Demo workspace is inactive or expired")

        crew = await self.session.scalar(
            select(Crew).where(Crew.id == data.crew_id).with_for_update()
        )
        if not crew or crew.workspace_id != actor.workspace_id:
            raise NotFoundError("Crew not found")
        crew_id = crew.id
        request_hash = CoordinationService.hash_request(data)
        existing = await self.coord_repo.check_idempotency(
            actor_id=actor.id,
            operation="create_incident",
            target_key=str(crew_id),
            key=idempotency_key,
            request_hash=request_hash,
        )
        if existing:
            return await self.session.get(Incident, UUID(existing["incident_id"]))

        if workspace is not None:
            incident_count = (
                await self.session.scalar(
                    select(func.count())
                    .select_from(Incident)
                    .where(Incident.workspace_id == workspace.id)
                )
            ) or 0
            if incident_count >= settings.public_demo_max_incidents_per_workspace:
                raise RateLimitedError(
                    "Maximum synthetic incidents reached for this demo workspace",
                    retry_after=300,
                )

        incident = await self.incident_repo.create_with_payload(
            crew_id=data.crew_id,
            location_ref=data.location_ref,
            pathway_code=data.pathway_code,
            acuity_code=data.acuity_code,
            fmc_at=data.fmc_at,
            workspace_id=crew.workspace_id,
        )

        # Add event
        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="incident.created",
            state_version=incident.state_version,
            payload={},
        )

        server_time = await get_server_time_utc(self.session)
        await self.coord_repo.store_idempotency(
            actor_id=actor.id,
            operation="create_incident",
            target_key=str(crew_id),
            key=idempotency_key,
            request_hash=request_hash,
            result_code="CREATED",
            response={"incident_id": str(incident.id)},
            expires_at=server_time + timedelta(hours=24),
        )
        await self.session.commit()
        return incident

    async def confirm_intake(
        self, incident_id: UUID, data: IncidentIntakeRequest, actor: User, idempotency_key: str
    ) -> Incident:
        """Confirm clinician-entered intake."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")
        if await self._replayed(incident, actor, "confirm_intake", idempotency_key, data):
            return incident

        # Check version
        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        # Check state allows intake
        if incident.state not in (IncidentState.CREATED, IncidentState.EN_ROUTE):
            raise InvalidTransitionError("Cannot confirm intake in current state")

        if data.observed_at > await get_server_time_utc(self.session) + timedelta(minutes=2):
            raise InvalidInputError("Observation is in the future")
        incident.location_ref = data.origin
        vitals = data.vitals.model_dump(exclude_none=True) if data.vitals else None

        # Update or create clinical payload
        if incident.clinical_payload:
            incident.clinical_payload.pathway_code = data.pathway_code
            incident.clinical_payload.acuity_code = data.acuity_code
            incident.clinical_payload.vitals = vitals
            incident.clinical_payload.observed_at = data.observed_at
        else:
            payload = ClinicalPayload(
                incident_id=incident.id,
                pathway_code=data.pathway_code,
                acuity_code=data.acuity_code,
                vitals=vitals,
                observed_at=data.observed_at,
            )
            self.session.add(payload)

        # Increment version
        incident.state_version += 1
        incident.version += 1

        # Add event
        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="intake.confirmed",
            state_version=incident.state_version,
            payload={},
        )

        await self._remember(incident, actor, "confirm_intake", idempotency_key, data)
        await self.session.commit()
        return incident

    async def mark_en_route(
        self, incident_id: UUID, data: IncidentEnRouteRequest, actor: User, idempotency_key: str
    ) -> Incident:
        """Mark incident as en route."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")
        if await self._replayed(incident, actor, "mark_en_route", idempotency_key, data):
            return incident

        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        if incident.state != IncidentState.CREATED:
            raise InvalidTransitionError("Incident must be in CREATED state")

        incident.state = IncidentState.EN_ROUTE
        incident.state_version += 1
        incident.version += 1

        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="incident.en_route",
            state_version=incident.state_version,
            payload={},
        )

        await self._remember(incident, actor, "mark_en_route", idempotency_key, data)
        await self.session.commit()
        return incident

    async def confirm_destination(
        self,
        incident_id: UUID,
        data: IncidentDestinationRequest,
        actor: User,
        idempotency_key: str,
    ) -> Incident:
        """Confirm destination (selected or alternate offer conversion)."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")
        if await self._replayed(incident, actor, "confirm_destination", idempotency_key, data):
            return incident

        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        if incident.destination_revision != data.expected_destination_revision:
            raise StaleVersionError("Destination revision mismatch")

        if incident.state not in (IncidentState.CREATED, IncidentState.EN_ROUTE):
            raise InvalidTransitionError("Cannot change destination in current state")

        # Use the same capacity transaction for both offer-conversion entry points.
        if data.offer_request_id:
            offer = await self.session.get(Request, data.offer_request_id)
            if (
                not offer
                or offer.incident_id != incident_id
                or offer.facility_id != data.facility_id
            ):
                raise NotFoundError("Offer not found")
            await CoordinationService(self.session).accept_alternate_offer(
                offer.id,
                AlternateOfferAcceptRequest(
                    expected_request_version=offer.version,
                    expected_destination_revision=data.expected_destination_revision,
                ),
                actor,
                idempotency_key,
            )
            return incident

        facility = await self.session.get(Facility, data.facility_id)
        if not facility or not facility.simulated or facility.workspace_id != incident.workspace_id:
            raise NotFoundError("Synthetic destination not found")

        if incident.destination_facility_id == data.facility_id:
            await self._remember(incident, actor, "confirm_destination", idempotency_key, data)
            await self.session.commit()
            return incident

        hold = await self.coord_repo.get_active_hold_for_incident(incident.id)
        if hold and hold.expires_at > await get_server_time_utc(self.session):
            raise InvalidTransitionError(
                "An active hold requires a safety diversion to change destination"
            )
        await self._close_coordination(incident, "DESTINATION_CHANGED", hold)

        # Update destination
        incident.destination_facility_id = data.facility_id
        incident.destination_revision += 1
        incident.state_version += 1
        incident.version += 1

        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="destination.changed",
            state_version=incident.state_version,
            payload={
                "facility_id": str(data.facility_id),
                "revision": incident.destination_revision,
            },
        )

        await self._remember(incident, actor, "confirm_destination", idempotency_key, data)
        await self.session.commit()
        return incident

    async def divert(
        self, incident_id: UUID, data: IncidentDiversionRequest, actor: User, idempotency_key: str
    ) -> Incident:
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")
        if await self._replayed(incident, actor, "divert", idempotency_key, data):
            return incident
        if (
            incident.state_version != data.expected_state_version
            or incident.destination_revision != data.expected_destination_revision
        ):
            raise StaleVersionError()
        if incident.state not in (IncidentState.CREATED, IncidentState.EN_ROUTE):
            raise InvalidTransitionError("Cannot divert in current state")
        facility = await self.session.get(Facility, data.facility_id)
        if not facility or not facility.simulated or facility.workspace_id != incident.workspace_id:
            raise NotFoundError("Synthetic destination not found")

        if incident.destination_facility_id == data.facility_id:
            await self._remember(incident, actor, "confirm_destination", idempotency_key, data)
            await self.session.commit()
            return incident

        hold = await self.coord_repo.get_active_hold_for_incident(incident.id)
        await self._close_coordination(incident, "SAFETY_DIVERSION", hold)
        incident.destination_facility_id = data.facility_id
        incident.destination_revision += 1
        incident.state_version += 1
        incident.version += 1
        await self.incident_repo.add_event(
            incident.id,
            "destination.changed",
            incident.state_version,
            {
                "facility_id": str(data.facility_id),
                "revision": incident.destination_revision,
                "forced": True,
            },
        )
        self.session.add(
            Audit(
                actor_id=actor.id,
                action="destination.changed",
                target_type="incident",
                target_ref=str(incident.id),
                reason_code="SAFETY_DIVERSION",
                ruleset_version=settings.ruleset_version,
            )
        )
        await self._remember(incident, actor, "divert", idempotency_key, data)
        await self.session.commit()
        return incident

    async def submit_vitals(
        self, incident_id: UUID, data: IncidentVitalsRequest, actor: User
    ) -> Incident:
        """Submit vitals sample."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        sample_key = str(data.sample_id)
        if await self._replayed(incident, actor, "submit_vitals", sample_key, data):
            return incident
        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        if incident.state not in (
            IncidentState.CREATED,
            IncidentState.EN_ROUTE,
            IncidentState.ARRIVED,
        ):
            raise InvalidTransitionError("Cannot record vitals in current state")
        if not incident.clinical_payload:
            raise InvalidTransitionError("Confirm intake before recording vitals")
        if data.observation_time > await get_server_time_utc(self.session) + timedelta(minutes=2):
            raise InvalidInputError("Observation is in the future")
        if data.observation_time < incident.clinical_payload.observed_at:
            raise InvalidInputError("Observation is older than the current sample")
        incident.clinical_payload.vitals = data.vitals.model_dump(exclude_none=True)
        incident.clinical_payload.observed_at = data.observation_time

        incident.state_version += 1
        incident.version += 1

        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="vitals.updated",
            state_version=incident.state_version,
            payload={},
        )

        await self._remember(incident, actor, "submit_vitals", sample_key, data)
        await self.session.commit()
        return incident

    async def mark_arrived(
        self, incident_id: UUID, data: IncidentArriveRequest, actor: User, idempotency_key: str
    ) -> Incident:
        """Mark incident as arrived."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")
        if await self._replayed(incident, actor, "mark_arrived", idempotency_key, data):
            return incident

        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        if incident.destination_revision != data.expected_destination_revision:
            raise StaleVersionError("Destination revision mismatch")

        if incident.state != IncidentState.EN_ROUTE:
            raise InvalidTransitionError("Incident must be EN_ROUTE")

        server_time = await get_server_time_utc(self.session)

        incident.state = IncidentState.ARRIVED
        incident.arrived_at = server_time
        incident.state_version += 1
        incident.version += 1

        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="incident.arrived",
            state_version=incident.state_version,
            payload={
                "facility_id": str(incident.destination_facility_id)
                if incident.destination_facility_id
                else None,
            },
        )

        await self._remember(incident, actor, "mark_arrived", idempotency_key, data)
        await self.session.commit()
        return incident

    async def handover(
        self,
        incident_id: UUID,
        data: IncidentHandoverRequest,
        actor: User,
        idempotency_key: str | None = None,
    ) -> Incident:
        """Hospital handover acknowledgement.

        The clinical handover is never blocked by accounting: when the hold
        cannot be consumed (missing, expired or not enough confirmed capacity)
        the incident records an explicit UNRECONCILED accounting status
        instead of a faked consumption.
        """
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        if actor.role != UserRole.HOSPITAL or actor.facility_id != incident.destination_facility_id:
            raise ForbiddenError("Only the receiving hospital performs handover")
        if idempotency_key and await self._replayed(
            incident, actor, "handover", idempotency_key, data
        ):
            return incident
        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        if incident.state != IncidentState.ARRIVED:
            raise InvalidTransitionError("Incident must be ARRIVED")

        if not data.acknowledgement:
            raise InvalidTransitionError("Handover requires acknowledgement")

        # Lock order (documented protocol): incident -> hold -> capacity.
        hold = await self.coord_repo.get_active_hold_for_incident(incident.id)
        consumed = bool(
            hold
            and hold.facility_id == actor.facility_id
            and await self.coord_repo.consume_hold_capacity(hold)
        )
        incident.handover_accounting_status = (
            HandoverAccountingStatus.CONSUMED if consumed else HandoverAccountingStatus.UNRECONCILED
        )
        if not consumed:
            await self._close_coordination(incident, "HANDOVER", hold)
        else:
            await self._close_coordination(incident, "HANDOVER")
        server_time = await get_server_time_utc(self.session)

        incident.state = IncidentState.HANDED_OVER
        incident.handed_over_at = server_time
        incident.state_version += 1
        incident.version += 1
        if incident.clinical_payload:
            incident.clinical_payload.purge_at = server_time + timedelta(hours=24)

        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="incident.handed_over",
            state_version=incident.state_version,
            payload={
                "hold_id": str(hold.id) if hold else None,
                "handover_accounting_status": incident.handover_accounting_status.value,
            },
        )
        self.session.add(
            Audit(
                actor_id=actor.id,
                action="incident.handed_over",
                target_type="incident",
                target_ref=str(incident.id),
                reason_code=incident.handover_accounting_status.value,
                ruleset_version=settings.ruleset_version,
            )
        )

        if idempotency_key:
            await self._remember(incident, actor, "handover", idempotency_key, data)
        await self.session.commit()
        return incident

    async def cancel(
        self, incident_id: UUID, data: IncidentCancelRequest, actor: User, idempotency_key: str
    ) -> Incident:
        """Cancel incident."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")
        if await self._replayed(incident, actor, "cancel", idempotency_key, data):
            return incident

        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        if incident.state in (IncidentState.HANDED_OVER, IncidentState.CANCELLED):
            raise InvalidTransitionError("Cannot cancel in current state")

        server_time = await get_server_time_utc(self.session)

        incident.state = IncidentState.CANCELLED
        incident.cancelled_at = server_time
        incident.state_version += 1
        incident.version += 1
        if incident.clinical_payload:
            incident.clinical_payload.purge_at = server_time + timedelta(hours=24)
        await self._close_coordination(
            incident,
            "INCIDENT_CANCELLED",
            await self.coord_repo.get_active_hold_for_incident(incident.id),
        )

        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="incident.cancelled",
            state_version=incident.state_version,
            payload={},
        )

        await self._remember(incident, actor, "cancel", idempotency_key, data)
        await self.session.commit()
        return incident

    async def get_incident(self, incident_id: UUID) -> Incident | None:
        """Get incident with relations."""
        return await self.incident_repo.get_with_relations(incident_id)

    async def _close_coordination(self, incident: Incident, reason: str, hold=None) -> None:
        for request in await self.coord_repo.cancel_open_requests(incident.id, reason):
            await self.incident_repo.add_event(
                incident.id,
                "request.closed",
                incident.state_version,
                {"request_id": str(request.id), "state": "CANCELLED"},
            )
        if hold is not None:
            server_time = await get_server_time_utc(self.session)
            state = HoldState.EXPIRED if hold.expires_at <= server_time else HoldState.RELEASED
            await self.coord_repo.end_hold(hold, state)
            await self.incident_repo.add_event(
                incident.id,
                f"hold.{hold.state.value.lower()}",
                incident.state_version,
                {"hold_id": str(hold.id)},
            )

    async def _replayed(
        self, incident: Incident, actor: User, operation: str, key: str, data: BaseModel
    ) -> bool:
        return bool(
            await self.coord_repo.check_idempotency(
                actor_id=actor.id,
                operation=operation,
                target_key=str(incident.id),
                key=key,
                request_hash=CoordinationService.hash_request(data),
            )
        )

    async def _remember(
        self, incident: Incident, actor: User, operation: str, key: str, data: BaseModel
    ) -> None:
        server_time = await get_server_time_utc(self.session)
        await self.coord_repo.store_idempotency(
            actor_id=actor.id,
            operation=operation,
            target_key=str(incident.id),
            key=key,
            request_hash=CoordinationService.hash_request(data),
            result_code="OK",
            response={"incident_id": str(incident.id)},
            expires_at=server_time + timedelta(hours=24),
        )
