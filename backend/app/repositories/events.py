"""Events repository for outbox and event sequencing."""

from typing import Optional, List
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload

from app.models.events import IncidentEvent, Outbox
from app.models.incident import Incident


class EventRepository:
    """Repository for event operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def add_event(
        self,
        incident_id: UUID,
        event_type: str,
        state_version: int,
        payload: dict,
    ) -> IncidentEvent:
        """Add event to incident sequence."""
        # Get next sequence
        result = await self.session.execute(
            select(func.coalesce(func.max(IncidentEvent.sequence), 0) + 1).where(
                IncidentEvent.incident_id == incident_id
            )
        )
        next_sequence = result.scalar_one()

        event = IncidentEvent(
            incident_id=incident_id,
            sequence=next_sequence,
            event_type=event_type,
            state_version=state_version,
            payload=payload,
        )
        self.session.add(event)
        await self.session.flush()
        return event

    async def get_events_after(
        self, incident_id: UUID, after_sequence: int, limit: int = 100
    ) -> List[IncidentEvent]:
        """Get events after a sequence number."""
        result = await self.session.execute(
            select(IncidentEvent)
            .where(
                IncidentEvent.incident_id == incident_id,
                IncidentEvent.sequence > after_sequence,
            )
            .order_by(IncidentEvent.sequence)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_latest_sequence(self, incident_id: UUID) -> int:
        """Get latest event sequence for incident."""
        result = await self.session.execute(
            select(func.coalesce(func.max(IncidentEvent.sequence), 0)).where(
                IncidentEvent.incident_id == incident_id
            )
        )
        return result.scalar_one()

    async def add_outbox(
        self, incident_id: UUID, sequence: int
    ) -> Outbox:
        """Add outbox entry for event delivery."""
        outbox = Outbox(
            incident_id=incident_id,
            sequence=sequence,
            attempts=0,
            next_attempt_at=datetime.now(timezone.utc),
        )
        self.session.add(outbox)
        await self.session.flush()
        return outbox

    async def get_undelivered_outbox(self, limit: int = 100) -> List[Outbox]:
        """Get undelivered outbox entries."""
        result = await self.session.execute(
            select(Outbox)
            .where(
                Outbox.delivered_at.is_(None),
                Outbox.next_attempt_at <= datetime.now(timezone.utc),
            )
            .order_by(Outbox.next_attempt_at)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def mark_outbox_delivered(self, outbox: Outbox) -> Outbox:
        """Mark outbox entry as delivered."""
        outbox.delivered_at = datetime.now(timezone.utc)
        await self.session.flush()
        return outbox

    async def increment_outbox_attempt(self, outbox: Outbox) -> Outbox:
        """Increment outbox attempt count and schedule next."""
        from datetime import timedelta
        outbox.attempts += 1
        # Exponential backoff: 1s, 2s, 4s, 8s, 16s, 30s, 30s...
        delay = min(30, 2 ** (outbox.attempts - 1))
        outbox.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
        await self.session.flush()
        return outbox


# Import datetime at top level
from datetime import datetime, timezone