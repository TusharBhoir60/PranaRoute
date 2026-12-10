"""Authentication schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.user import UserRole


class LoginRequest(BaseModel):
    """Login request."""

    login: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=100)
    model_config = ConfigDict(extra="forbid")


class DemoSessionCreateRequest(BaseModel):
    """Create or join an isolated public demo workspace session (never admin)."""

    role: Literal["CREW", "DISPATCH", "HOSPITAL"]
    workspace_code: str | None = Field(default=None, min_length=4, max_length=32)
    facility_fixture_key: str | None = Field(default=None, min_length=1, max_length=50)
    crew_label: str | None = Field(default=None, min_length=1, max_length=100)
    model_config = ConfigDict(extra="forbid")


class DemoFacilityOption(BaseModel):
    """Synthetic facility option exposed to public demo role selection."""

    fixture_key: str
    display_name: str
    model_config = ConfigDict(extra="forbid")


class DemoOptionsResponse(BaseModel):
    """Available public self-service demo options (synthetic, non-admin)."""

    enabled: bool
    roles: list[Literal["CREW", "DISPATCH", "HOSPITAL"]]
    facilities: list[DemoFacilityOption]
    crews: list[str]
    workspace_ttl_seconds: int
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
    workspace_id: str | None = None
    public_demo: bool = False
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
    is_public_demo: bool = False
    workspace_id: UUID | None = None
    workspace_code: str | None = None
    workspace_expires_at: datetime | None = None
    model_config = ConfigDict(extra="forbid", from_attributes=True)
