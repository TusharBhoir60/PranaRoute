"""Hold routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.guards import require_csrf_protection, require_object_permission
from app.core.auth import get_current_user_id
from app.core.database import get_db
from app.core.errors import ForbiddenError
from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.hold import HoldReleaseRequest, HoldRenewRequest, HoldResponse
from app.services.coordination import CoordinationService

router = APIRouter(prefix="/holds", tags=["holds"])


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


@router.post("/{hold_id}/renew", response_model=HoldResponse)
async def renew_hold(
    hold_id: UUID,
    data: HoldRenewRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Renew hold (hospital)."""
    check_permission(current_user, "hold:renew")
    await require_object_permission(db, current_user, "hold:renew", "hold", hold_id)

    service = CoordinationService(db)
    hold = await service.renew_hold(hold_id, data, current_user, idempotency_key)
    return HoldResponse.model_validate(hold)


@router.post("/{hold_id}/release", response_model=HoldResponse)
async def release_hold(
    hold_id: UUID,
    data: HoldReleaseRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Release hold (crew or hospital)."""
    check_permission(current_user, "hold:release")
    await require_object_permission(db, current_user, "hold:release", "hold", hold_id)

    service = CoordinationService(db)
    hold = await service.release_hold(hold_id, data, current_user, idempotency_key)
    return HoldResponse.model_validate(hold)
