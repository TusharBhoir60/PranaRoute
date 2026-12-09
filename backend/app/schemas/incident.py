"""Incident schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.models.incident import HandoverAccountingStatus, IncidentState
from app.schemas.events import EventResponse
from app.schemas.hold import HoldResponse
from app.schemas.ranking import RankResponse
from app.schemas.request import RequestResponse


class SyntheticVitals(BaseModel):
    """Allowlisted demonstration measurements entered by a crew member."""

    heart_rate: int | None = Field(default=None, ge=0)
    spo2: int | None = Field(default=None, ge=0, le=100)
    systolic_bp: int | None = Field(default=None, ge=0)
    diastolic_bp: int | None = Field(default=None, ge=0)
    model_config = ConfigDict(extra="forbid")


class CrewSummary(BaseModel):
    """Demo crew identity summary for incident assignment."""

    id: UUID
    demo_label: str
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class IncidentCreate(BaseModel):
    """Create incident request."""

    crew_id: UUID
    location_ref: str = Field(..., min_length=1, max_length=200)
    pathway_code: Literal["STEMI_SUSPECTED"] | None = None
    acuity_code: Literal["RED", "YELLOW", "GREEN"] | None = None
    fmc_at: datetime | None = None
    model_config = ConfigDict(extra="forbid")


class IncidentResponse(BaseModel):
    """Incident response."""

    id: UUID
    crew_id: UUID
    state: IncidentState
    destination_facility_id: UUID | None = None
    destination_revision: int
    state_version: int
    fmc_at: datetime | None = None
    location_ref: str
    simulated: bool
    created_at: datetime
    arrived_at: datetime | None = None
    handed_over_at: datetime | None = None
    cancelled_at: datetime | None = None
    handover_accounting_status: HandoverAccountingStatus | None = None
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class IncidentIntakeRequest(BaseModel):
    """Confirm clinician-entered intake."""

    pathway_code: Literal["STEMI_SUSPECTED"]
    acuity_code: Literal["RED", "YELLOW", "GREEN"]
    origin: str = Field(..., min_length=1, max_length=200)  # Location reference
    vitals: SyntheticVitals | None = None
    observed_at: AwareDatetime
    expected_state_version: int
    model_config = ConfigDict(extra="forbid")


class IncidentEnRouteRequest(BaseModel):
    """Mark incident as en route."""

    expected_state_version: int
    model_config = ConfigDict(extra="forbid")


class IncidentDestinationRequest(BaseModel):
    """Confirm destination (selected or alternate offer conversion)."""

    facility_id: UUID
    rank_snapshot_id: UUID | None = None
    expected_state_version: int
    expected_destination_revision: int
    offer_request_id: UUID | None = None  # For alternate offer conversion
    model_config = ConfigDict(extra="forbid")


class IncidentVitalsRequest(BaseModel):
    """Submit vitals sample."""

    sample_id: UUID
    observation_time: AwareDatetime
    vitals: SyntheticVitals
    expected_state_version: int
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def require_measurement(self):
        if not self.vitals.model_dump(exclude_none=True):
            raise ValueError("Enter at least one synthetic measurement")
        return self


class IncidentDiversionRequest(BaseModel):
    facility_id: UUID
    expected_state_version: int
    expected_destination_revision: int
    reason: str = Field(min_length=1, max_length=100)
    model_config = ConfigDict(extra="forbid")


class IncidentPreAlertResponse(BaseModel):
    incident_id: UUID
    pathway_code: str
    acuity_code: str
    vitals: SyntheticVitals | None = None
    observed_at: datetime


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


class IncidentSnapshotResponse(BaseModel):
    """Authoritative incident snapshot for recovery (T11)."""

    incident: IncidentResponse
    events: list[EventResponse]
    active_hold: HoldResponse | None
    requests: list[RequestResponse]
    latest_rank: RankResponse | None
    next_sequence: int
    snapshot_at: datetime
    model_config = ConfigDict(extra="forbid")
