"""Authentication routes (private staff login and isolated public demo sessions)."""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.events import manager
from app.api.v1.guards import get_current_user, require_csrf_protection
from app.core.auth import (
    clear_csrf_cookie,
    decode_token,
    require_allowed_http_origin,
    secure_session_cookies,
    set_session_cookies,
)
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import (
    DemoOptionsResponse,
    DemoSessionCreateRequest,
    LoginRequest,
    LoginResponse,
    UserResponse,
)
from app.services.auth import AuthService
from app.services.workspace import DemoWorkspaceService, client_rate_limit_key

router = APIRouter(prefix="/auth", tags=["auth"])


def _extract_bearer_or_cookie_token(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header[7:]
    return request.cookies.get(settings.session_cookie_name)


@router.get("/demo/options", response_model=DemoOptionsResponse)
async def get_public_demo_options():
    """Return synthetic role and facility metadata available for self-service demo sessions."""
    return DemoWorkspaceService.get_demo_options()


@router.post("/demo", response_model=LoginResponse, response_model_exclude_none=True)
async def create_public_demo_session(
    data: DemoSessionCreateRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    """Create or join an isolated temporary public demo workspace without credentials."""
    require_allowed_http_origin(request)
    login_response = await DemoWorkspaceService(db).start_demo_session(
        data, client_key=client_rate_limit_key(request)
    )
    set_session_cookies(response, login_response.access_token or "", login_response.expires_in)
    if request.headers.get("x-session-mode") == "cookie":
        login_response.access_token = None
    return login_response


@router.post("/login", response_model=LoginResponse, response_model_exclude_none=True)
async def login(
    data: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    """Authenticate a private staff/admin account and set a host-only session cookie."""
    require_allowed_http_origin(request)
    login_response = await AuthService(db).login(data)
    set_session_cookies(response, login_response.access_token or "", login_response.expires_in)
    if request.headers.get("x-session-mode") == "cookie":
        login_response.access_token = None
    return login_response


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    _csrf: None = Depends(require_csrf_protection),
):
    """Close incident subscriptions, revoke ephemeral demo users, and clear session cookies."""
    token = _extract_bearer_or_cookie_token(request)
    if token:
        await manager.close_session(token)
        payload = decode_token(token)
        if payload and isinstance(payload.get("sub"), str):
            from uuid import UUID

            try:
                user = await db.get(User, UUID(payload["sub"]))
            except ValueError:
                user = None
            if user is not None and user.is_public_demo:
                user.active = False
                await db.commit()

    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=secure_session_cookies(),
        samesite="lax",
    )
    clear_csrf_cookie(response)
    return {"message": "Logged out"}


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the active session identity, crew assignment, and workspace summary."""
    return await AuthService(db).user_response(current_user)
