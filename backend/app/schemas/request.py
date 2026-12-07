"""Request schemas."""

from typing import Optional, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime

from app.models.coordination import RequestState, RequestKind


class RequestCreate(BaseModel):
    """Create request for hospital."""

    facility_id: UUID
    expected_state_version: int
    expected_destination_revision: int
    rank_snapshot_id: UUID
    model_config = ConfigDict(extra="forbid")


class RequestResponse(BaseModel):
    """Request response."""

    id: UUID
    incident_id: UUID
    facility_id: UUID
    destination_revision: int
    state: RequestState
    kind: RequestKind
    bundle: Dict[str, Any]
    expires_at: datetime
    offer_expires_at: Optional[datetime] = None
    version: int
    reason_code: Optional[str] = None
    created_at: datetime
    responded_at: Optional[datetime] = None
    response_actor: Optional[str] = None
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class RequestAcceptRequest(BaseModel):
    """Accept request (hospital)."""

    expected_request_version: int
    expected_destination_revision: int
    model_config = ConfigDict(extra="forbid")


class RequestRejectRequest(BaseModel):
    """Reject request (hospital)."""

    expected_request_version: int
    expected_destination_revision: int
    reason: str = Field(..., max_length=100)
    model_config = ConfigDict(extra="forbid")