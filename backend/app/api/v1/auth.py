"""Authentication routes."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.events import manager
from app.api.v1.guards import require_csrf_protection
from app.core.auth import (
    clear_csrf_cookie,
    generate_csrf_token,
    get_current_user_id,
    require_allowed_http_origin,
    secure_session_cookies,
    set_csrf_cookie,
)
from app.core.config import settings
from app.core.database import get_db
from app.schemas.auth import LoginRequest, LoginResponse, UserResponse
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse, response_model_exclude_none=True)
async def login(
    data: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    """Authenticate and set a host-only session cookie."""
    require_allowed_http_origin(request)
    login_response = await AuthService(db).login(data)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=login_response.access_token,
        httponly=True,
        secure=secure_session_cookies(),
        samesite="lax",
        max_age=login_response.expires_in,
        path="/",
    )
    set_csrf_cookie(response, generate_csrf_token())
    if request.headers.get("x-session-mode") == "cookie":
        login_response.access_token = None
    return login_response


@router.post("/logout")
async def logout(
    request: Request, response: Response, _csrf: None = Depends(require_csrf_protection)
):
    """Close incident subscriptions and clear session cookies."""
    token = request.cookies.get(settings.session_cookie_name)
    if token:
        await manager.close_session(token)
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
async def get_me(request: Request, db: AsyncSession = Depends(get_db)):
    """Get the active session identity and assigned crew."""
    auth = AuthService(db)
    user = await auth.get_user(get_current_user_id(request))
    if user is None or not user.active:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return await auth.user_response(user)
