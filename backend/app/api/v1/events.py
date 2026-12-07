"""Events routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.guards import require_object_permission
from app.core.auth import get_current_user_id
from app.core.database import get_db
from app.core.errors import ForbiddenError
from app.models.events import IncidentEvent
from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.events import EventResponse, EventsListResponse

router = APIRouter(prefix="/incidents", tags=["events"])


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Get current authenticated user."""
    user_id = get_current_user_id(request)
    user_repo = BaseRepository(User, db)
    user = await user_repo.get(user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


def check_permission(user: User, permission: str) -> None:
    """Check if user has permission."""
    from app.core.auth import has_permission

    if not has_permission(user.role.value, permission):
        raise ForbiddenError(f"Permission denied: {permission}")


@router.get("/{incident_id}/events", response_model=EventsListResponse)
async def get_events(
    incident_id: UUID,
    request: Request,
    after: int = Query(0, ge=0, alias="after"),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get events for incident after sequence."""
    check_permission(current_user, "incident:events")
    await require_object_permission(db, current_user, "incident:events", "incident", incident_id)

    result = await db.execute(
        select(IncidentEvent)
        .where(
            IncidentEvent.incident_id == incident_id,
            IncidentEvent.sequence > after,
        )
        .order_by(IncidentEvent.sequence)
        .limit(limit)
    )
    events = result.scalars().all()

    next_seq = after + len(events) if events else None

    return EventsListResponse(
        events=[EventResponse.model_validate(e) for e in events],
        next_sequence=next_seq,
    )
