"""Incident service."""

from typing import Optional, List
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.incident import Incident, ClinicalPayload, IncidentState
from app.models.user import User
from app.repositories.incident import IncidentRepository
from app.repositories.events import EventRepository
from app.schemas.incident import (
    IncidentCreate,
    IncidentIntakeRequest,
    IncidentEnRouteRequest,
    IncidentDestinationRequest,
    IncidentVitalsRequest,
    IncidentArriveRequest,
    IncidentHandoverRequest,
    IncidentCancelRequest,
)
from app.core.errors import (
    NotFoundError,
    ForbiddenError,
    StaleVersionError,
    InvalidTransitionError,
)
from app.core.clock import get_server_time_utc


class IncidentService:
    """Incident management service."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.incident_repo = IncidentRepository(session)
        self.event_repo = EventRepository(session)

    async def create_incident(self, data: IncidentCreate, actor: User) -> Incident:
        """Create a new incident."""
        incident = await self.incident_repo.create_with_payload(
            crew_id=data.crew_id,
            location_ref=data.location_ref,
            pathway_code=data.pathway_code,
            acuity_code=data.acuity_code,
            fmc_at=data.fmc_at,
        )

        # Add event
        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="incident.created",
            state_version=incident.state_version,
            payload={
                "crew_id": str(data.crew_id),
                "location_ref": data.location_ref,
            },
        )

        await self.session.commit()
        return incident

    async def confirm_intake(
        self, incident_id: UUID, data: IncidentIntakeRequest, actor: User
    ) -> Incident:
        """Confirm clinician-entered intake."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        # Check version
        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        # Check state allows intake
        if incident.state not in (IncidentState.CREATED, IncidentState.EN_ROUTE):
            raise InvalidTransitionError("Cannot confirm intake in current state")

        # Update or create clinical payload
        if incident.clinical_payload:
            incident.clinical_payload.pathway_code = data.pathway_code
            incident.clinical_payload.acuity_code = data.acuity_code
            incident.clinical_payload.vitals = data.vitals
            incident.clinical_payload.observed_at = data.observed_at
        else:
            payload = ClinicalPayload(
                incident_id=incident.id,
                pathway_code=data.pathway_code,
                acuity_code=data.acuity_code,
                vitals=data.vitals,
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
            payload={
                "pathway_code": data.pathway_code,
                "acuity_code": data.acuity_code,
            },
        )

        await self.session.commit()
        return incident

    async def mark_en_route(
        self, incident_id: UUID, data: IncidentEnRouteRequest, actor: User
    ) -> Incident:
        """Mark incident as en route."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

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

        await self.session.commit()
        return incident

    async def confirm_destination(
        self, incident_id: UUID, data: IncidentDestinationRequest, actor: User
    ) -> Incident:
        """Confirm destination (selected or alternate offer conversion)."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        if incident.destination_revision != data.expected_destination_revision:
            raise StaleVersionError("Destination revision mismatch")

        # Check if converting an alternate offer
        if data.offer_request_id:
            from app.models.coordination import Request, RequestState, RequestKind
            offer = await self.session.get(Request, data.offer_request_id)
            if not offer or offer.incident_id != incident_id:
                raise NotFoundError("Offer not found")
            if offer.state != RequestState.ACCEPTED_OFFER:
                raise InvalidTransitionError("Offer not in accepted state")
            if offer.kind != RequestKind.ALTERNATE:
                raise InvalidTransitionError("Not an alternate offer")

            # Convert offer to selected request - this will be handled by coordination service
            pass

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
                "offer_conversion": data.offer_request_id is not None,
            },
        )

        await self.session.commit()
        return incident

    async def submit_vitals(
        self, incident_id: UUID, data: IncidentVitalsRequest, actor: User
    ) -> Incident:
        """Submit vitals sample."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        # In a real implementation, store vitals sample
        # For now, just update clinical payload if exists
        if incident.clinical_payload:
            incident.clinical_payload.vitals = data.vitals

        incident.state_version += 1
        incident.version += 1

        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="vitals.updated",
            state_version=incident.state_version,
            payload={
                "sample_id": data.sample_id,
                "observation_time": data.observation_time.isoformat(),
            },
        )

        await self.session.commit()
        return incident

    async def mark_arrived(
        self, incident_id: UUID, data: IncidentArriveRequest, actor: User
    ) -> Incident:
        """Mark incident as arrived."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        if incident.destination_revision != data.expected_destination_revision:
            raise StaleVersionError("Destination revision mismatch")

        if incident.state != IncidentState.EN_ROUTE:
            raise InvalidTransitionError("Incident must be EN_ROUTE")

        from datetime import datetime, timezone
        incident.state = IncidentState.ARRIVED
        incident.arrived_at = datetime.now(timezone.utc)
        incident.state_version += 1
        incident.version += 1

        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="incident.arrived",
            state_version=incident.state_version,
            payload={
                "facility_id": str(incident.destination_facility_id) if incident.destination_facility_id else None,
            },
        )

        await self.session.commit()
        return incident

    async def handover(
        self, incident_id: UUID, data: IncidentHandoverRequest, actor: User
    ) -> Incident:
        """Hospital handover acknowledgement."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        if incident.state != IncidentState.ARRIVED:
            raise InvalidTransitionError("Incident must be ARRIVED")

        if not data.acknowledgement:
            raise InvalidTransitionError("Handover requires acknowledgement")

        from datetime import datetime, timezone
        incident.state = IncidentState.HANDED_OVER
        incident.handed_over_at = datetime.now(timezone.utc)
        incident.state_version += 1
        incident.version += 1

        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="incident.handed_over",
            state_version=incident.state_version,
            payload={},
        )

        await self.session.commit()
        return incident

    async def cancel(
        self, incident_id: UUID, data: IncidentCancelRequest, actor: User
    ) -> Incident:
        """Cancel incident."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        if incident.state in (IncidentState.HANDED_OVER, IncidentState.CANCELLED):
            raise InvalidTransitionError("Cannot cancel in current state")

        from datetime import datetime, timezone
        incident.state = IncidentState.CANCELLED
        incident.cancelled_at = datetime.now(timezone.utc)
        incident.state_version += 1
        incident.version += 1

        await self.incident_repo.add_event(
            incident_id=incident.id,
            event_type="incident.cancelled",
            state_version=incident.state_version,
            payload={"reason": data.reason},
        )

        await self.session.commit()
        return incident

    async def get_incident(self, incident_id: UUID) -> Optional[Incident]:
        """Get incident with relations."""
        return await self.incident_repo.get_with_relations(incident_id)

    async def list_incidents_for_crew(self, crew_id: UUID) -> List[Incident]:
        """List active incidents for crew."""
        return await self.incident_repo.get_active_for_crew(crew_id)