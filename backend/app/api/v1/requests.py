"""Request routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.guards import require_csrf_protection, require_object_permission
from app.core.auth import get_current_user_id
from app.core.database import get_db
from app.core.errors import ForbiddenError
from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.request import (
    AlternateOfferAcceptRequest,
    AlternateOfferHospitalAcceptRequest,
    AlternateOfferHospitalRejectRequest,
    RequestAcceptRequest,
    RequestCreate,
    RequestRejectRequest,
    RequestResponse,
)
from app.services.coordination import CoordinationService

router = APIRouter(prefix="/incidents", tags=["requests"])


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


@router.post(
    "/{incident_id}/requests", response_model=RequestResponse, status_code=status.HTTP_201_CREATED
)
async def create_request(
    incident_id: UUID,
    data: RequestCreate,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Create a hospital request for an incident."""
    check_permission(current_user, "incident:request")
    await require_object_permission(db, current_user, "incident:request", "incident", incident_id)

    service = CoordinationService(db)
    req = await service.create_request(incident_id, data, current_user, idempotency_key)
    return RequestResponse.model_validate(req)


@router.post("/requests/{request_id}/accept", response_model=dict)
async def accept_request(
    request_id: UUID,
    data: RequestAcceptRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Accept request (hospital)."""
    check_permission(current_user, "request:accept")
    await require_object_permission(db, current_user, "request:accept", "request", request_id)

    service = CoordinationService(db)
    response = await service.accept_request(request_id, data, current_user, idempotency_key)
    return response


@router.post("/requests/{request_id}/reject", response_model=RequestResponse)
async def reject_request(
    request_id: UUID,
    data: RequestRejectRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Reject request (hospital)."""
    check_permission(current_user, "request:reject")
    await require_object_permission(db, current_user, "request:reject", "request", request_id)

    service = CoordinationService(db)
    req = await service.reject_request(request_id, data, current_user, idempotency_key)
    return RequestResponse.model_validate(req)


@router.post("/requests/{request_id}/accept-alternate", response_model=dict)
async def accept_alternate_offer(
    request_id: UUID,
    data: AlternateOfferAcceptRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Accept alternate offer (crew).

    Converts the alternate offer to a selected request, creates a hold,
    and updates the destination revision. Only the crew can accept.
    """
    check_permission(current_user, "incident:destination")
    await require_object_permission(
        db, current_user, "incident:destination", "incident", request_id
    )

    service = CoordinationService(db)
    response = await service.accept_alternate_offer(request_id, data, current_user, idempotency_key)
    return response


@router.post("/requests/{request_id}/accept-alternate-hospital", response_model=RequestResponse)
async def hospital_accept_alternate_offer(
    request_id: UUID,
    data: AlternateOfferHospitalAcceptRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Hospital accepts alternate offer.

    Converts the alternate offer to a selected request (ACCEPTED_HELD).
    The crew must still confirm the destination change.
    Only the hospital at the alternate facility can accept.
    """
    check_permission(current_user, "request:accept")
    await require_object_permission(db, current_user, "request:accept", "request", request_id)

    service = CoordinationService(db)
    req = await service.hospital_accept_alternate_offer(
        request_id, data, current_user, idempotency_key
    )
    return RequestResponse.model_validate(req)


@router.post("/requests/{request_id}/reject-alternate-hospital", response_model=RequestResponse)
async def hospital_reject_alternate_offer(
    request_id: UUID,
    data: AlternateOfferHospitalRejectRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Hospital rejects alternate offer.

    Only the hospital at the alternate facility can reject.
    """
    check_permission(current_user, "request:reject")
    await require_object_permission(db, current_user, "request:reject", "request", request_id)

    service = CoordinationService(db)
    req = await service.hospital_reject_alternate_offer(
        request_id, data, current_user, idempotency_key
    )
    return RequestResponse.model_validate(req)
