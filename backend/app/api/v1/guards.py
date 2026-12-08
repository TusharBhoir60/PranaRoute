"""Shared authorization helpers for the API layer.

Every read and write checks the role *and* the object: a hospital may only
act on its own facility, a crew only on its own incidents.
"""

from uuid import UUID

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_csrf_token
from app.core.errors import ForbiddenError
from app.models.user import User
from app.services.auth import AuthService


async def require_object_permission(
    db: AsyncSession,
    user: User,
    permission: str,
    target_type: str,
    target_id: UUID,
) -> None:
    """Raise ForbiddenError unless the user may act on this object."""
    auth_service = AuthService(db)
    allowed = await auth_service.check_object_permission(user, permission, target_type, target_id)
    if not allowed:
        raise ForbiddenError(f"Permission denied: {permission}")


async def require_csrf_protection(request: Request) -> None:
    """Dependency that enforces CSRF protection for state-changing requests."""
    require_csrf_token(request)
