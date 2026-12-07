"""Hospital schemas."""

from typing import Optional, List, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from decimal import Decimal

from app.models.facility import (
    StabilizationStatus,
    ServiceExistsStatus,
    StaffedStatus,
    EquipmentStatus,
    OperationalStatus,
)
from app.models.coordination import RequestState, RequestKind


class HospitalResponse(BaseModel):
    """Hospital/facility response for crew/dispatch."""

    id: UUID
    fixture_key: str
    display_name: str
    lat: Decimal
    lon: Decimal
    stabilization_status: StabilizationStatus
    simulated: bool
    registry_id: Optional[str] = None
    capabilities: List["CapabilitySummary"]
    resource_capacities: List["ResourceCapacitySummary"]
    latest_readiness: List["ReadinessSummary"]
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class FacilitySummary(BaseModel):
    """Simplified facility summary for list views."""

    id: UUID
    fixture_key: str
    display_name: str
    lat: Decimal
    lon: Decimal
    stabilization_status: StabilizationStatus
    simulated: bool
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class CapabilitySummary(BaseModel):
    """Capability summary."""

    service_code: str
    exists_status: ServiceExistsStatus
    staffed_status: StaffedStatus
    equipment_status: EquipmentStatus
    operational_status: OperationalStatus
    observed_at: datetime
    source: str
    version: int
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class ResourceCapacitySummary(BaseModel):
    """Resource capacity summary."""

    resource_type: str
    staffed_free_count: int
    operational_status: OperationalStatus
    observed_at: datetime
    version: int
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class ReadinessSummary(BaseModel):
    """Latest readiness report summary."""

    resource_type: str
    source: str
    observed_at: Optional[datetime]
    received_at: datetime
    count: Optional[int]
    operational_status: OperationalStatus
    data_quality: str  # HIGH, MEDIUM, LOW, UNKNOWN
    model_config = ConfigDict(extra="forbid")


class ReadinessReportRequest(BaseModel):
    """Submit readiness report (hospital)."""

    resource_type: str = Field(..., max_length=50)
    source_event_id: str = Field(..., max_length=100)
    source_version: int = 1
    observed_at: Optional[datetime] = None
    count: Optional[int] = Field(default=None, ge=0)
    operational_status: OperationalStatus
    simulated: bool = True
    model_config = ConfigDict(extra="forbid")


class ReadinessReportResponse(BaseModel):
    """Readiness report submission response."""

    id: UUID
    disposition: str  # ACCEPTED, IGNORED, CONFLICT, REJECTED
    message: str
    model_config = ConfigDict(extra="forbid")


class HospitalRequestListItem(BaseModel):
    """Request list item for hospital view."""

    id: UUID
    incident_id: UUID
    destination_revision: int
    state: RequestState
    kind: RequestKind
    bundle: Dict[str, Any]
    expires_at: datetime
    offer_expires_at: Optional[datetime] = None
    created_at: datetime
    model_config = ConfigDict(extra="forbid", from_attributes=True)