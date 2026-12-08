"""Outbox delivery background task.

Processes the outbox table and delivers event notifications via WebSocket
and other channels. Runs periodically to ensure at-least-once delivery.
"""

import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import select

from app.api.v1.events import publish_event_notification
from app.core.database import async_session_maker
from app.models.events import Outbox

logger = logging.getLogger(__name__)


async def process_outbox(limit: int = 100):
    """Process undelivered outbox entries.

    This function should be called periodically (e.g., every few seconds)
    to deliver event notifications.
    """
    async with async_session_maker() as session:
        # Get undelivered outbox entries
        result = await session.execute(
            select(Outbox)
            .where(
                Outbox.delivered_at.is_(None),
                Outbox.next_attempt_at <= datetime.now(timezone.utc),
            )
            .order_by(Outbox.next_attempt_at)
            .limit(limit)
        )
        outbox_entries = list(result.scalars().all())

        for outbox in outbox_entries:
            try:
                # Get the event
                from app.models.events import IncidentEvent

                event_result = await session.execute(
                    select(IncidentEvent).where(
                        IncidentEvent.incident_id == outbox.incident_id,
                        IncidentEvent.sequence == outbox.sequence,
                    )
                )
                event = event_result.scalar_one_or_none()

                if event:
                    # Publish via WebSocket
                    await publish_event_notification(outbox.incident_id, event)

                    # Mark as delivered
                    outbox.delivered_at = datetime.now(timezone.utc)
                else:
                    # Event not found - increment attempt
                    outbox.attempts += 1
                    from datetime import timedelta

                    delay = min(30, 2 ** (outbox.attempts - 1))
                    outbox.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=delay)

            except Exception:
                # On any error, increment attempt and schedule retry
                outbox.attempts += 1
                from datetime import timedelta

                delay = min(30, 2 ** (outbox.attempts - 1))
                outbox.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=delay)

            await session.flush()

        await session.commit()


async def outbox_worker(interval: float = 2.0):
    """Background worker that continuously processes the outbox."""
    while True:
        try:
            await process_outbox()
        except Exception:
            # Log error but continue
            logger.exception("Outbox worker error")
        await asyncio.sleep(interval)


def start_outbox_worker(interval: float = 2.0):
    """Start the outbox worker as a background task."""
    return asyncio.create_task(outbox_worker(interval))
