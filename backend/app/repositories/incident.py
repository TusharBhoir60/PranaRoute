"""Incident repository."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.coordination import Request, RequestState
from app.models.events import IncidentEvent
from app.models.incident import ClinicalPayload, Incident, IncidentState
from app.repositories.base import BaseRepository

if TYPE_CHECKING:  # pragma: no cover - typing only
    from app.models.coordination import Hold


class IncidentRepository(BaseRepository[Incident]):
    """Incident repository with specialized queries."""

    def __init__(self, session: AsyncSession):
        super().__init__(Incident, session)

    async def get_with_relations(self, id: UUID) -> Incident | None:
        """Get incident with all relations loaded."""
        result = await self.session.execute(
            select(Incident)
            .options(
                selectinload(Incident.crew),
                selectinload(Incident.destination_facility),
                selectinload(Incident.clinical_payload),
                selectinload(Incident.rank_snapshots),
                selectinload(Incident.requests),
                selectinload(Incident.events),
            )
            .where(Incident.id == id)
        )
        return result.scalar_one_or_none()

    async def get_active_for_crew(self, crew_id: UUID) -> list[Incident]:
        """Get active incidents for a crew."""
        result = await self.session.execute(
            select(Incident)
            .where(
                Incident.crew_id == crew_id,
                Incident.state.in_(
                    [IncidentState.CREATED, IncidentState.EN_ROUTE, IncidentState.ARRIVED]
                ),
            )
            .order_by(Incident.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_by_crew_and_state(self, crew_id: UUID, state: IncidentState) -> Incident | None:
        """Get incident by crew and state (for single active incident per crew)."""
        result = await self.session.execute(
            select(Incident)
            .where(Incident.crew_id == crew_id, Incident.state == state)
            .order_by(Incident.created_at.desc())
        )
        return result.scalar_one_or_none()

    async def create_with_payload(
        self,
        crew_id: UUID,
        location_ref: str,
        pathway_code: str | None = None,
        acuity_code: str | None = None,
        fmc_at: datetime | None = None,
        workspace_id: UUID | None = None,
    ) -> Incident:
        """Create incident with clinical payload."""
        from datetime import datetime

        incident = Incident(
            crew_id=crew_id,
            workspace_id=workspace_id,
            location_ref=location_ref,
            fmc_at=fmc_at,
            simulated=True,
        )
        self.session.add(incident)
        await self.session.flush()

        if pathway_code and acuity_code:
            payload = ClinicalPayload(
                incident_id=incident.id,
                pathway_code=pathway_code,
                acuity_code=acuity_code,
                observed_at=datetime.now(timezone.utc),
            )
            self.session.add(payload)
            await self.session.flush()

        return incident

    async def lock_incident(self, id: UUID) -> Incident | None:
        """Lock incident for update."""
        from sqlalchemy.orm import selectinload

        result = await self.session.execute(
            select(Incident)
            .where(Incident.id == id)
            .options(selectinload(Incident.clinical_payload))
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def increment_state_version(self, incident: Incident) -> Incident:
        """Increment incident state version."""
        incident.state_version += 1
        incident.version += 1
        await self.session.flush()
        return incident

    async def get_pending_request(self, incident_id: UUID) -> Request | None:
        """Get pending request for incident."""
        from app.models.coordination import Request

        result = await self.session.execute(
            select(Request)
            .where(Request.incident_id == incident_id, Request.state == RequestState.PENDING)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def get_active_hold(self, incident_id: UUID) -> Optional["Hold"]:
        """Get active hold for incident."""
        from app.models.coordination import Hold, HoldState

        result = await self.session.execute(
            select(Hold)
            .where(Hold.incident_id == incident_id, Hold.state == HoldState.ACTIVE)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def add_event(
        self,
        incident_id: UUID,
        event_type: str,
        state_version: int,
        payload: dict,
    ) -> IncidentEvent:
        """Add an event to the incident sequence.

        The incident row is locked while the sequence number is taken, so two
        writers never produce a gap or a duplicate sequence number.
        Also creates an outbox entry for notification delivery.
        """
        from app.core.event_payload import minimize_event_payload

        await self.session.flush()
        incident = await self.lock_incident(incident_id)

        result = await self.session.execute(
            select(func.coalesce(func.max(IncidentEvent.sequence), 0)).where(
                IncidentEvent.incident_id == incident_id
            )
        )
        highest = result.scalar_one()
        sequence = max(incident.last_event_sequence if incident else 0, highest) + 1

        if incident is not None:
            incident.last_event_sequence = sequence

        event = IncidentEvent(
            incident_id=incident_id,
            sequence=sequence,
            event_type=event_type,
            state_version=state_version,
            payload=minimize_event_payload(payload),
        )
        self.session.add(event)
        await self.session.flush()

        # Create outbox entry for notification delivery
        from datetime import datetime, timezone

        from app.models.events import Outbox

        outbox = Outbox(
            incident_id=incident_id,
            sequence=sequence,
            attempts=0,
            next_attempt_at=datetime.now(timezone.utc),
        )
        self.session.add(outbox)
        await self.session.flush()

        return event
