"""Apply bounded synthetic request and hold expiry transitions."""

import asyncio
import logging

from sqlalchemy import and_, func, or_, select

from app.core.database import get_db_context
from app.models.coordination import Hold, HoldState, Request, RequestState
from app.services.coordination import CoordinationService
from app.services.workspace import cleanup_expired_demo_workspaces

logger = logging.getLogger(__name__)


async def run_coordination_worker() -> None:
    sweep_counter = 0
    while True:
        try:
            async with get_db_context() as session:
                request_ids = list(
                    await session.scalars(
                        select(Request.id)
                        .where(
                            or_(
                                and_(
                                    Request.state == RequestState.PENDING,
                                    Request.expires_at <= func.clock_timestamp(),
                                ),
                                and_(
                                    Request.state == RequestState.ACCEPTED_OFFER,
                                    Request.offer_expires_at <= func.clock_timestamp(),
                                ),
                            )
                        )
                        .order_by(Request.expires_at)
                        .limit(50)
                    )
                )
                holds = list(
                    await session.execute(
                        select(Hold.id, Hold.incident_id)
                        .where(
                            Hold.state == HoldState.ACTIVE,
                            Hold.expires_at <= func.clock_timestamp(),
                        )
                        .order_by(Hold.expires_at)
                        .limit(50)
                    )
                )

            for request_id in request_ids:
                async with get_db_context() as session:
                    await CoordinationService(session).expire_request(request_id)
            for hold_id, incident_id in holds:
                async with get_db_context() as session:
                    await CoordinationService(session).expire_hold(hold_id, incident_id)

            sweep_counter += 1
            if sweep_counter >= 60:
                sweep_counter = 0
                async with get_db_context() as session:
                    purged = await cleanup_expired_demo_workspaces(session, limit=20)
                    if purged:
                        await session.commit()
        except Exception:
            logger.warning(
                "Could not apply synthetic coordination expiry transitions", exc_info=False
            )
        await asyncio.sleep(1)
