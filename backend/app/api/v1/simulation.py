"""Simulation routes (admin only)."""

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.guards import require_csrf_protection
from app.core.auth import get_current_user_id
from app.core.database import get_db
from app.core.errors import ForbiddenError
from app.models.user import User
from app.repositories.base import BaseRepository

router = APIRouter(prefix="/simulation", tags=["simulation"])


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


@router.post("/reset")
async def reset_simulation(
    request: Request,
    fixture_scenario: str = "default",
    confirm: bool = False,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Reset simulation state (admin only)."""
    check_permission(current_user, "admin:reset")

    if not confirm:
        raise HTTPException(status_code=400, detail="Confirmation required")

    # In reality, this would truncate and re-seed all demo data
    # For now, return success
    return {
        "message": "Simulation reset",
        "scenario": fixture_scenario,
    }


@router.post("/run")
async def run_simulation(
    request: Request,
    seed: int = 42,
    policy: str = "pranaroute",
    scenario: str = "default",
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Run simulation (P1)."""
    check_permission(current_user, "admin:simulation")

    # P1 feature - not implemented in MVP
    return {
        "message": "Simulation not yet implemented",
        "seed": seed,
        "policy": policy,
        "scenario": scenario,
    }
