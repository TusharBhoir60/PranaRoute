"""Hospital routes."""

from uuid import UUID
from fastapi import APIRouter, Depends, Request, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.readiness import ReadinessService
from app.services.auth import AuthService
from app.schemas.hospital import HospitalResponse, ReadinessReportRequest, ReadinessReportResponse, HospitalRequestListItem
from app.models.user import User
from app.core.auth import get_current_user_id
from app.core.errors import ForbiddenError
from app.repositories.base import BaseRepository
from app.models.facility import Facility
from app.models.coordination import Request, RequestState
from sqlalchemy import select
from sqlalchemy.orm import selectinload

router = APIRouter(prefix="/hospitals", tags=["hospitals"])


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


@router.get("", response_model=List[HospitalResponse])
async def list_hospitals(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List hospitals with capabilities and capacities."""
    check_permission(current_user, "hospital:read")
    
    # Get all facilities with capabilities and capacities
    result = await db.execute(
        select(Facility)
        .options(
            selectinload(Facility.capabilities),
            selectinload(Facility.resource_capacities),
        )
        .where(Facility.simulated == True)
        .order_by(Facility.display_name)
    )
    facilities = result.scalars().all()
    
    return [HospitalResponse.model_validate(f) for f in facilities]


@router.get("/{facility_id}", response_model=HospitalResponse)
async def get_hospital(
    facility_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get hospital details."""
    check_permission(current_user, "hospital:read")
    
    result = await db.execute(
        select(Facility)
        .options(
            selectinload(Facility.capabilities),
            selectinload(Facility.resource_capacities),
        )
        .where(Facility.id == facility_id)
    )
    facility = result.scalar_one_or_none()
    if not facility:
        raise HTTPException(status_code=404, detail="Hospital not found")
    
    return HospitalResponse.model_validate(facility)


@router.post("/{facility_id}/readiness", response_model=ReadinessReportResponse)
async def submit_readiness(
    facility_id: UUID,
    data: ReadinessReportRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Submit readiness report (hospital staff)."""
    check_permission(current_user, "hospital:readiness")
    
    # Verify facility ownership
    if current_user.role.value == "HOSPITAL" and current_user.facility_id != facility_id:
        raise ForbiddenError("Cannot report for other facility")
    
    service = ReadinessService(db)
    response = await service.submit_readiness(facility_id, data, current_user)
    return response


@router.get("/{facility_id}/requests", response_model=List[HospitalRequestListItem])
async def list_hospital_requests(
    facility_id: UUID,
    request: Request,
    state: str = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List incoming requests for hospital."""
    check_permission(current_user, "request:read")
    
    if current_user.role.value == "HOSPITAL" and current_user.facility_id != facility_id:
        raise ForbiddenError("Cannot view other facility requests")
    
    stmt = select(Request).where(Request.facility_id == facility_id)
    if state:
        stmt = stmt.where(Request.state == state)
    stmt = stmt.order_by(Request.created_at.desc())
    
    result = await db.execute(stmt)
    requests = result.scalars().all()
    
    return [HospitalRequestListItem.model_validate(r) for r in requests]