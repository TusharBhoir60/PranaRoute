"""Authentication schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.user import UserRole


class LoginRequest(BaseModel):
    """Login request."""

    login: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=100)
    model_config = ConfigDict(extra="forbid")


class LoginResponse(BaseModel):
    """Login response."""

    access_token: str | None = None
    token_type: str = "bearer"
    expires_in: int
    user: "UserResponse"
    demo_mode: bool = True
    model_config = ConfigDict(extra="forbid")


class TokenData(BaseModel):
    """Token payload data."""

    sub: str  # user ID
    role: UserRole
    facility_id: str | None = None
    exp: int
    model_config = ConfigDict(extra="forbid")


class UserResponse(BaseModel):
    """User response (no password hash)."""

    id: UUID
    login: str
    role: UserRole
    facility_id: UUID | None = None
    active: bool
    created_at: datetime
    crew_id: UUID | None = None
    crew_label: str | None = None
    model_config = ConfigDict(extra="forbid", from_attributes=True)
