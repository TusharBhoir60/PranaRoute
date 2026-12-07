"""Authentication schemas."""

from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime

from app.models.user import UserRole


class LoginRequest(BaseModel):
    """Login request."""

    login: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=100)
    model_config = ConfigDict(extra="forbid")


class LoginResponse(BaseModel):
    """Login response."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: "UserResponse"
    demo_mode: bool = True
    model_config = ConfigDict(extra="forbid")


class TokenData(BaseModel):
    """Token payload data."""

    sub: str  # user ID
    role: UserRole
    facility_id: Optional[str] = None
    exp: int
    model_config = ConfigDict(extra="forbid")


class UserResponse(BaseModel):
    """User response (no password hash)."""

    id: UUID
    login: str
    role: UserRole
    facility_id: Optional[UUID] = None
    active: bool
    created_at: datetime
    model_config = ConfigDict(extra="forbid", from_attributes=True)