"""Incident routes."""

from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, Request, Header, HTTPException, status, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.incident import IncidentService
from app.services.auth import AuthService
from app.schemas.incident import (
    IncidentCreate,
    IncidentResponse,
    IncidentIntakeRequest,
    IncidentEnRouteRequest,
    IncidentDestinationRequest,
    IncidentVitalsRequest,
    IncidentArriveRequest,
    IncidentHandoverRequest,
    IncidentCancelRequest,
)
from app.models.user import User
from app.core.auth import get_current_user_id
from app.core.errors import ForbiddenError
from app.repositories.base import BaseRepository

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


def check_object_permission(user: User, permission: str, target_type: str, target_id: UUID) -> None:
    """Check object-level permission (simplified)."""
    # In reality, this would call AuthService.check_object_permission
    # For now, basic role checks
    if target_type == "incident":
        if user.role.value == "HOSPITAL":
            # Hospital can only access their own facility incidents
            # This would need a DB check
            pass
    # For demo, allow all authenticated users
    pass


@router.post("", response_model=IncidentResponse, status_code=status.HTTP_201_CREATED)
async def create_incident(
    data: IncidentCreate,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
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
                CrewMember.active == True,
            )
        )
        if not result.scalar_one_or_none():
            raise ForbiddenError("Not a member of this crew")

    service = IncidentService(db)
    incident = await service.create_incident(data, current_user)
    return IncidentResponse.model_validate(incident)


@router.get("", response_model=List[IncidentResponse])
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
                CrewMember.active == True,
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
    check_object_permission(current_user, "incident:read", "incident", incident_id)
    
    return IncidentResponse.model_validate(incident)


@router.post("/{incident_id}/intake", response_model=IncidentResponse)
async def confirm_intake(
    incident_id: UUID,
    data: IncidentIntakeRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Confirm clinician-entered intake."""
    check_permission(current_user, "incident:update")
    check_object_permission(current_user, "incident:update", "incident", incident_id)
    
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
):
    """Mark incident as en route."""
    check_permission(current_user, "incident:update")
    check_object_permission(current_user, "incident:update", "incident", incident_id)
    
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
):
    """Confirm destination (selected or alternate offer conversion)."""
    check_permission(current_user, "incident:destination")
    check_object_permission(current_user, "incident:destination", "incident", incident_id)
    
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
):
    """Submit vitals sample."""
    check_permission(current_user, "incident:vitals")
    check_object_permission(current_user, "incident:vitals", "incident", incident_id)
    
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
):
    """Mark incident as arrived."""
    check_permission(current_user, "incident:arrive")
    check_object_permission(current_user, "incident:arrive", "incident", incident_id)
    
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
):
    """Hospital handover acknowledgement."""
    check_permission(current_user, "incident:handover")
    check_object_permission(current_user, "incident:handover", "incident", incident_id)
    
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
):
    """Cancel incident."""
    check_permission(current_user, "incident:cancel")
    check_object_permission(current_user, "incident:cancel", "incident", incident_id)
    
    service = IncidentService(db)
    incident = await service.cancel(incident_id, data, current_user)
    return IncidentResponse.model_validate(incident)


# Import at top level
from sqlalchemy import select
from app.models.user import CrewMember