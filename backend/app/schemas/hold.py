"""Hold schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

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
    ended_at: datetime | None = None
    at_risk: bool = Field(validation_alias=AliasChoices("risk_at_risk", "at_risk"))
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class HoldRenewRequest(BaseModel):
    """Renew hold (hospital)."""

    expected_hold_version: int
    latest_eta_minutes: int = Field(ge=0)
    model_config = ConfigDict(extra="forbid")


class HoldReleaseRequest(BaseModel):
    """Release hold (crew or hospital)."""

    expected_hold_version: int
    reason: str = Field(..., max_length=100)
    model_config = ConfigDict(extra="forbid")
