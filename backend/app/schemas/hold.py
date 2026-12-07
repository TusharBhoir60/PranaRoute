"""Hold schemas."""

from typing import Optional, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime

from app.models.coordination import HoldState


class HoldResponse(BaseModel):
    """Hold response."""

    id: UUID
    incident_id: UUID
    facility_id: UUID
    request_id: UUID
    state: HoldState
    expires_at: datetime
    version: int
    created_at: datetime
    ended_at: Optional[datetime] = None
    at_risk: bool
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class HoldRenewRequest(BaseModel):
    """Renew hold (hospital)."""

    expected_hold_version: int
    latest_eta_minutes: int
    model_config = ConfigDict(extra="forbid")


class HoldReleaseRequest(BaseModel):
    """Release hold (crew or hospital)."""

    expected_hold_version: int
    reason: str = Field(..., max_length=100)
    model_config = ConfigDict(extra="forbid")