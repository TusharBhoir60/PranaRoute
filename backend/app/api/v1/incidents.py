"""Incident routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.guards import require_csrf_protection, require_object_permission
from app.core.auth import get_current_user_id
from app.core.database import get_db
from app.core.errors import ForbiddenError
from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.incident import (
    IncidentArriveRequest,
    IncidentCancelRequest,
    IncidentCreate,
    IncidentDestinationRequest,
    IncidentEnRouteRequest,
    IncidentHandoverRequest,
    IncidentIntakeRequest,
    IncidentResponse,
    IncidentSnapshotResponse,
    IncidentVitalsRequest,
)
from app.services.incident import IncidentService

router = APIRouter(prefix="/incidents", tags=["incidents"])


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


@router.post("", response_model=IncidentResponse, status_code=status.HTTP_201_CREATED)
async def create_incident(
    data: IncidentCreate,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Create a new incident."""
    check_permission(current_user, "incident:create")

    # Verify crew membership for crew users
    if current_user.role.value == "CREW":
        from app.models.crew import CrewMember

        result = await db.execute(
            select(CrewMember).where(
                CrewMember.crew_id == data.crew_id,
                CrewMember.user_id == current_user.id,
                CrewMember.active.is_(True),
            )
        )
        if not result.scalar_one_or_none():
            raise ForbiddenError("Not a member of this crew")

    service = IncidentService(db)
    incident = await service.create_incident(data, current_user)
    return IncidentResponse.model_validate(incident)


@router.get("", response_model=list[IncidentResponse])
async def list_incidents(
    request: Request,
    state: str = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List incidents (scoped to user's role)."""
    service = IncidentService(db)

    if current_user.role.value == "CREW":
        # Get crew membership
        from app.models.crew import CrewMember

        result = await db.execute(
            select(CrewMember).where(
                CrewMember.user_id == current_user.id,
                CrewMember.active.is_(True),
            )
        )
        crew_member = result.scalar_one_or_none()
        if not crew_member:
            return []
        incidents = await service.list_incidents_for_crew(crew_member.crew_id)
        return [IncidentResponse.model_validate(i) for i in incidents]

    # Dispatch and admin see all
    # Hospital sees their facility incidents
    # Simplified for demo
    return []


@router.get("/{incident_id}", response_model=IncidentResponse)
async def get_incident(
    incident_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get incident details."""
    service = IncidentService(db)
    incident = await service.get_incident(incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    # Check object permission
    await require_object_permission(db, current_user, "incident:read", "incident", incident_id)

    return IncidentResponse.model_validate(incident)


@router.get("/{incident_id}/snapshot", response_model=IncidentSnapshotResponse)
async def get_snapshot(
    incident_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get authoritative incident snapshot for recovery (T11).

    Returns the incident state, recent events, and the next event sequence number.
    Client uses this to recover after disconnect by comparing sequence numbers.
    """
    await require_object_permission(db, current_user, "incident:read", "incident", incident_id)

    service = IncidentService(db)
    incident = await service.get_incident(incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    # Get events after the client's last known sequence (if provided via query param)
    # For full snapshot, return all events
    from app.repositories.events import EventRepository

    event_repo = EventRepository(db)
    events = await event_repo.get_events_after(incident_id, 0, limit=500)

    # Compute next sequence from actual events table (authoritative source)
    max_sequence = max((e.sequence for e in events), default=0)
    next_sequence = max_sequence + 1

    from datetime import datetime, timezone

    return IncidentSnapshotResponse(
        incident=IncidentResponse.model_validate(incident),
        events=[
            {
                "sequence": e.sequence,
                "event_type": e.event_type,
                "state_version": e.state_version,
                "payload": e.payload,
            }
            for e in events
        ],
        next_sequence=next_sequence,
        snapshot_at=datetime.now(timezone.utc),
    )


@router.post("/{incident_id}/intake", response_model=IncidentResponse)
async def confirm_intake(
    incident_id: UUID,
    data: IncidentIntakeRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Confirm clinician-entered intake."""
    check_permission(current_user, "incident:update")
    await require_object_permission(db, current_user, "incident:update", "incident", incident_id)

    service = IncidentService(db)
    incident = await service.confirm_intake(incident_id, data, current_user)
    return IncidentResponse.model_validate(incident)


@router.post("/{incident_id}/en-route", response_model=IncidentResponse)
async def mark_en_route(
    incident_id: UUID,
    data: IncidentEnRouteRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Mark incident as en route."""
    check_permission(current_user, "incident:update")
    await require_object_permission(db, current_user, "incident:update", "incident", incident_id)

    service = IncidentService(db)
    incident = await service.mark_en_route(incident_id, data, current_user)
    return IncidentResponse.model_validate(incident)


@router.post("/{incident_id}/destination", response_model=IncidentResponse)
async def confirm_destination(
    incident_id: UUID,
    data: IncidentDestinationRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Confirm destination (selected or alternate offer conversion)."""
    check_permission(current_user, "incident:destination")
    await require_object_permission(
        db, current_user, "incident:destination", "incident", incident_id
    )

    service = IncidentService(db)
    incident = await service.confirm_destination(incident_id, data, current_user)
    return IncidentResponse.model_validate(incident)


@router.post("/{incident_id}/vitals", response_model=IncidentResponse)
async def submit_vitals(
    incident_id: UUID,
    data: IncidentVitalsRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Submit vitals sample."""
    check_permission(current_user, "incident:vitals")
    await require_object_permission(db, current_user, "incident:vitals", "incident", incident_id)

    service = IncidentService(db)
    incident = await service.submit_vitals(incident_id, data, current_user)
    return IncidentResponse.model_validate(incident)


@router.post("/{incident_id}/arrive", response_model=IncidentResponse)
async def mark_arrived(
    incident_id: UUID,
    data: IncidentArriveRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Mark incident as arrived."""
    check_permission(current_user, "incident:arrive")
    await require_object_permission(db, current_user, "incident:arrive", "incident", incident_id)

    service = IncidentService(db)
    incident = await service.mark_arrived(incident_id, data, current_user)
    return IncidentResponse.model_validate(incident)


@router.post("/{incident_id}/handover", response_model=IncidentResponse)
async def handover(
    incident_id: UUID,
    data: IncidentHandoverRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Hospital handover acknowledgement."""
    check_permission(current_user, "incident:handover")
    await require_object_permission(db, current_user, "incident:handover", "incident", incident_id)

    service = IncidentService(db)
    incident = await service.handover(incident_id, data, current_user)
    return IncidentResponse.model_validate(incident)


@router.post("/{incident_id}/cancel", response_model=IncidentResponse)
async def cancel_incident(
    incident_id: UUID,
    data: IncidentCancelRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Cancel incident."""
    check_permission(current_user, "incident:cancel")
    await require_object_permission(db, current_user, "incident:cancel", "incident", incident_id)

    service = IncidentService(db)
    incident = await service.cancel(incident_id, data, current_user)
    return IncidentResponse.model_validate(incident)
