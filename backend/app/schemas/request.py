"""Request schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.coordination import RequestKind, RequestState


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
    bundle: dict[str, Any]
    expires_at: datetime
    offer_expires_at: datetime | None = None
    version: int
    reason_code: str | None = None
    created_at: datetime
    responded_at: datetime | None = None
    response_actor: str | None = None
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


class AlternateOfferAcceptRequest(BaseModel):
    """Accept alternate offer (crew)."""

    expected_request_version: int
    expected_destination_revision: int
    model_config = ConfigDict(extra="forbid")


class AlternateOfferHospitalAcceptRequest(BaseModel):
    """Hospital accepts alternate offer."""

    expected_request_version: int
    expected_destination_revision: int
    model_config = ConfigDict(extra="forbid")


class AlternateOfferHospitalRejectRequest(BaseModel):
    """Hospital rejects alternate offer."""

    expected_request_version: int
    expected_destination_revision: int
    reason: str = Field(..., max_length=100)
    model_config = ConfigDict(extra="forbid")
