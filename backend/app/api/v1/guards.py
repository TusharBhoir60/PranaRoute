"""Shared authentication, session validation, and authorization guards."""

from typing import Any
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_auth_context, require_csrf_token
from app.core.clock import get_server_time_utc
from app.core.config import settings
from app.core.database import get_db
from app.core.errors import ForbiddenError
from app.models.user import DemoWorkspace, User, UserRole
from app.services.auth import AuthService
from app.services.workspace import enforce_public_demo_mutation_rate_limit


async def validate_session_user(
    db: AsyncSession,
    user_id: UUID,
    payload: dict[str, Any] | None = None,
) -> User:
    """Resolve and verify active user, role, and ephemeral workspace validity."""
    user = await db.get(User, user_id, populate_existing=True)
    if not user or not user.active:
        raise HTTPException(status_code=401, detail="Not authenticated")

    if payload is not None:
        expected_ws = str(user.workspace_id) if user.workspace_id else None
        if payload.get("workspace_id") != expected_ws:
            raise HTTPException(status_code=401, detail="Not authenticated")
        if bool(payload.get("public_demo", False)) != bool(user.is_public_demo):
            raise HTTPException(status_code=401, detail="Not authenticated")

    if user.is_public_demo or user.workspace_id is not None:
        if not settings.demo_mode or not settings.public_demo_auth_enabled:
            raise HTTPException(status_code=401, detail="Public demo disabled")
        if user.role == UserRole.ADMIN:
            raise ForbiddenError("Administrator access forbidden for public demo sessions")
        if not user.workspace_id:
            raise HTTPException(status_code=401, detail="Invalid workspace session")
        workspace = await db.get(DemoWorkspace, user.workspace_id, populate_existing=True)
        server_time = await get_server_time_utc(db)
        if not workspace or not workspace.active or workspace.expires_at <= server_time:
            raise HTTPException(status_code=401, detail="Demo workspace expired")

    return user


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Get current authenticated active user (enforcing workspace isolation & expiry)."""
    user_id, payload = get_current_auth_context(request)
    return await validate_session_user(db, user_id, payload)


async def get_current_mutation_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Validate active user and enforce public demo mutation budgets before writes."""
    user = await get_current_user(request, db)
    enforce_public_demo_mutation_rate_limit(request, user)
    return user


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
