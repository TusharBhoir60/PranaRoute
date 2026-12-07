"""Incident schemas."""

from typing import Optional, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from decimal import Decimal

from app.models.incident import IncidentState


class IncidentCreate(BaseModel):
    """Create incident request."""

    crew_id: UUID
    location_ref: str = Field(..., min_length=1, max_length=200)
    pathway_code: Optional[str] = Field(default=None, max_length=50)
    acuity_code: Optional[str] = Field(default=None, max_length=50)
    fmc_at: Optional[datetime] = None
    model_config = ConfigDict(extra="forbid")


class IncidentResponse(BaseModel):
    """Incident response."""

    id: UUID
    crew_id: UUID
    state: IncidentState
    destination_facility_id: Optional[UUID] = None
    destination_revision: int
    state_version: int
    fmc_at: Optional[datetime] = None
    location_ref: str
    simulated: bool
    created_at: datetime
    arrived_at: Optional[datetime] = None
    handed_over_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class IncidentIntakeRequest(BaseModel):
    """Confirm clinician-entered intake."""

    pathway_code: str = Field(..., max_length=50)
    acuity_code: str = Field(..., max_length=50)
    origin: str = Field(..., max_length=200)  # Location reference
    vitals: Optional[Dict[str, Any]] = None
    observed_at: datetime
    expected_state_version: int
    model_config = ConfigDict(extra="forbid")


class IncidentEnRouteRequest(BaseModel):
    """Mark incident as en route."""

    expected_state_version: int
    model_config = ConfigDict(extra="forbid")


class IncidentDestinationRequest(BaseModel):
    """Confirm destination (selected or alternate offer conversion)."""

    facility_id: UUID
    rank_snapshot_id: Optional[UUID] = None
    expected_state_version: int
    expected_destination_revision: int
    offer_request_id: Optional[UUID] = None  # For alternate offer conversion
    model_config = ConfigDict(extra="forbid")


class IncidentVitalsRequest(BaseModel):
    """Submit vitals sample."""

    sample_id: str = Field(..., max_length=100)
    observation_time: datetime
    vitals: Dict[str, Any]  # Allowlisted synthetic vitals only
    expected_state_version: int
    model_config = ConfigDict(extra="forbid")


class IncidentArriveRequest(BaseModel):
    """Mark incident as arrived."""

    expected_state_version: int
    expected_destination_revision: int
    model_config = ConfigDict(extra="forbid")


class IncidentHandoverRequest(BaseModel):
    """Hospital handover acknowledgement."""

    expected_state_version: int
    acknowledgement: bool = True
    model_config = ConfigDict(extra="forbid")


class IncidentCancelRequest(BaseModel):
    """Cancel incident."""

    expected_state_version: int
    reason: str = Field(..., max_length=200)
    model_config = ConfigDict(extra="forbid")