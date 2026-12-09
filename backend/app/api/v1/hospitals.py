"""Hospital routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.guards import require_csrf_protection, require_object_permission
from app.core.auth import get_current_user_id
from app.core.database import get_db
from app.core.errors import ForbiddenError, MissingPreconditionError
from app.models.coordination import Request as CoordinationRequest
from app.models.coordination import RequestState
from app.models.facility import Facility
from app.models.user import User, UserRole
from app.repositories.base import BaseRepository
from app.schemas.hospital import (
    CapabilitySummary,
    FacilitySummary,
    HospitalRequestListItem,
    HospitalResponse,
    ReadinessReportRequest,
    ReadinessReportResponse,
    ReadinessSummary,
    ResourceCapacitySummary,
)
from app.services.readiness import ReadinessService

router = APIRouter(prefix="/hospitals", tags=["hospitals"])


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Get current authenticated user."""
    user_id = get_current_user_id(request)
    user_repo = BaseRepository(User, db)
    user = await user_repo.get(user_id)
    if not user or not user.active:
        raise HTTPException(status_code=401, detail="User not found")
    return user


def check_permission(user: User, permission: str) -> None:
    """Check if user has permission."""
    from app.core.auth import has_permission

    if not has_permission(user.role.value, permission):
        raise ForbiddenError(f"Permission denied: {permission}")


@router.get("", response_model=list[FacilitySummary])
async def list_hospitals(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List hospitals with capabilities and capacities."""
    check_permission(current_user, "hospital:read")

    # Get all facilities with capabilities and capacities
    stmt = select(Facility).where(Facility.simulated.is_(True))
    if current_user.role == UserRole.HOSPITAL:
        stmt = stmt.where(Facility.id == current_user.facility_id)
    result = await db.execute(stmt.order_by(Facility.display_name))
    facilities = result.scalars().all()

    return [FacilitySummary.model_validate(f) for f in facilities]


@router.get("/{facility_id}", response_model=HospitalResponse)
async def get_hospital(
    facility_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get hospital details."""
    check_permission(current_user, "hospital:read")
    await require_object_permission(db, current_user, "hospital:read", "facility", facility_id)

    result = await db.execute(
        select(Facility)
        .options(
            selectinload(Facility.capabilities),
            selectinload(Facility.resource_capacities),
            selectinload(Facility.readiness_reports),
        )
        .where(Facility.id == facility_id)
    )
    facility = result.scalar_one_or_none()
    if not facility:
        raise HTTPException(status_code=404, detail="Hospital not found")

    # Transform to HospitalResponse
    capabilities = [
        CapabilitySummary(
            service_code=c.service_code,
            exists_status=c.exists_status,
            staffed_status=c.staffed_status,
            equipment_status=c.equipment_status,
            operational_status=c.operational_status,
            observed_at=c.observed_at,
            source=c.source.value,
            version=c.version,
        )
        for c in facility.capabilities
    ]

    resource_capacities = [
        ResourceCapacitySummary(
            resource_type=rc.resource_type,
            staffed_free_count=rc.staffed_free_count,
            operational_status=rc.operational_status,
            observed_at=rc.observed_at,
            version=rc.version,
        )
        for rc in facility.resource_capacities
    ]

    latest_readiness = [
        ReadinessSummary(
            resource_type=rr.resource_type,
            source=rr.source.value,
            observed_at=rr.observed_at,
            received_at=rr.received_at,
            count=rr.count,
            operational_status=rr.operational_status,
            data_quality="HIGH",  # Simplified
        )
        for rr in facility.readiness_reports[:5]  # Latest 5
    ]

    return HospitalResponse(
        id=facility.id,
        fixture_key=facility.fixture_key,
        display_name=facility.display_name,
        lat=facility.lat,
        lon=facility.lon,
        stabilization_status=facility.stabilization_status,
        simulated=facility.simulated,
        registry_id=facility.registry_id,
        capabilities=capabilities,
        resource_capacities=resource_capacities,
        latest_readiness=latest_readiness,
    )


@router.post("/{facility_id}/readiness", response_model=ReadinessReportResponse)
async def submit_readiness(
    facility_id: UUID,
    data: ReadinessReportRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Submit readiness report (hospital staff)."""
    check_permission(current_user, "hospital:readiness")

    # Verify facility ownership
    if current_user.role.value == "HOSPITAL" and current_user.facility_id != facility_id:
        raise ForbiddenError("Cannot report for other facility")
    if data.expected_capacity_version is None and data.count is not None:
        raise MissingPreconditionError("A capacity update requires expected_capacity_version")

    service = ReadinessService(db)
    response = await service.submit_readiness(facility_id, data, current_user)
    return response


@router.get("/{facility_id}/requests", response_model=list[HospitalRequestListItem])
async def list_hospital_requests(
    facility_id: UUID,
    request: Request,
    state: RequestState | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List incoming requests for hospital."""
    check_permission(current_user, "request:read")

    if current_user.role != UserRole.HOSPITAL or current_user.facility_id != facility_id:
        raise ForbiddenError("Cannot view other facility requests")

    stmt = select(CoordinationRequest).where(CoordinationRequest.facility_id == facility_id)
    if state:
        stmt = stmt.where(CoordinationRequest.state == state)
    stmt = stmt.order_by(CoordinationRequest.created_at.desc()).limit(100)

    result = await db.execute(stmt)
    requests = result.scalars().all()

    return [HospitalRequestListItem.model_validate(r) for r in requests]
