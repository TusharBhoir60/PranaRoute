"""Ranking routes."""

from uuid import UUID
from fastapi import APIRouter, Depends, Request, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.ranking import RankingService
from app.services.auth import AuthService
from app.schemas.ranking import RankRequest, RankResponse
from app.models.user import User
from app.core.auth import get_current_user_id
from app.core.errors import ForbiddenError
from app.repositories.base import BaseRepository

router = APIRouter(prefix="/incidents", tags=["ranking"])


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


@router.post("/{incident_id}/rank", response_model=RankResponse, status_code=status.HTTP_201_CREATED)
async def rank_hospitals(
    incident_id: UUID,
    data: RankRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Rank hospitals for incident."""
    check_permission(current_user, "incident:rank")
    # Object permission check would go here
    
    service = RankingService(db)
    response = await service.rank_hospitals(incident_id, data, current_user)
    return response