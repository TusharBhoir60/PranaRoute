"""Ranking routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.guards import require_csrf_protection, require_object_permission
from app.core.auth import get_current_user_id
from app.core.database import get_db
from app.core.errors import ForbiddenError
from app.models.user import User, UserRole
from app.repositories.base import BaseRepository
from app.schemas.ranking import RankRequest, RankResponse
from app.services.ranking import RankingService

router = APIRouter(prefix="/incidents", tags=["ranking"])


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


@router.post(
    "/{incident_id}/rank", response_model=RankResponse, status_code=status.HTTP_201_CREATED
)
async def rank_hospitals(
    incident_id: UUID,
    data: RankRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Rank hospitals for incident."""
    if current_user.role not in (UserRole.CREW, UserRole.DISPATCH):
        raise ForbiddenError("Only crew or dispatch can rank facilities")
    check_permission(current_user, "incident:rank")
    await require_object_permission(db, current_user, "incident:rank", "incident", incident_id)

    service = RankingService(db)
    response = await service.rank_hospitals(incident_id, data)
    return response
