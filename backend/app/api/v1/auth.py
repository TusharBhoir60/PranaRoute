"""Authentication routes."""

from fastapi import APIRouter, Depends, Request, Response, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.auth import AuthService
from app.schemas.auth import LoginRequest, LoginResponse
from app.core.auth import get_current_user_id
from app.models.user import User
from app.repositories.base import BaseRepository

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(
    request: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    """Login with username/password, set session cookie."""
    auth_service = AuthService(db)
    login_response = await auth_service.login(request)

    # Set HttpOnly cookie
    response.set_cookie(
        key="pranaroute_session",
        value=login_response.access_token,
        httponly=True,
        secure=False,  # True in production with HTTPS
        samesite="lax",
        max_age=28800,
        path="/",
    )

    # Set CSRF cookie
    response.set_cookie(
        key="pranaroute_csrf",
        value="csrf-token-placeholder",  # In reality, generate proper CSRF token
        httponly=False,  # JavaScript needs to read this
        secure=False,
        samesite="lax",
        max_age=28800,
        path="/",
    )

    return login_response


@router.post("/logout")
async def logout(response: Response):
    """Logout and clear cookies."""
    response.delete_cookie("pranaroute_session", path="/")
    response.delete_cookie("pranaroute_csrf", path="/")
    return {"message": "Logged out"}


@router.get("/me")
async def get_me(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Get current user info."""
    from app.core.auth import get_current_user_id
    user_id = get_current_user_id(request)
    user_repo = BaseRepository(User, db)
    user = await user_repo.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "id": str(user.id),
        "login": user.login,
        "role": user.role.value,
        "facility_id": str(user.facility_id) if user.facility_id else None,
    }