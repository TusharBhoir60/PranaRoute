"""Authentication routes."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.guards import require_csrf_protection
from app.core.auth import (
    clear_csrf_cookie,
    generate_csrf_token,
    get_current_user_id,
    set_csrf_cookie,
)
from app.core.database import get_db
from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.auth import LoginRequest, LoginResponse
from app.services.auth import AuthService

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

    # Set HttpOnly session cookie
    response.set_cookie(
        key="pranaroute_session",
        value=login_response.access_token,
        httponly=True,
        secure=False,  # True in production with HTTPS
        samesite="lax",
        max_age=28800,
        path="/",
    )

    # Set CSRF cookie with generated token
    csrf_token = generate_csrf_token()
    set_csrf_cookie(response, csrf_token)

    return login_response


@router.post("/logout")
async def logout(response: Response, _csrf: None = Depends(require_csrf_protection)):
    """Logout and clear cookies."""
    response.delete_cookie("pranaroute_session", path="/")
    clear_csrf_cookie(response)
    return {"message": "Logged out"}


@router.get("/me")
async def get_me(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Get current user info."""
    user_id = get_current_user_id(request)
    user_repo = BaseRepository(User, db)
    user = await user_repo.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Get crew membership for crew users
    crew_id = None
    if user.role.value == "CREW":
        from app.models.user import CrewMember
        from sqlalchemy import select
        result = await db.execute(
            select(CrewMember.crew_id).where(
                CrewMember.user_id == user_id,
                CrewMember.active.is_(True)
            )
        )
        crew_id = result.scalar_one_or_none()
    
    return {
        "id": str(user.id),
        "login": user.login,
        "role": user.role.value,
        "facility_id": str(user.facility_id) if user.facility_id else None,
        "crew_id": str(crew_id) if crew_id else None,
    }
