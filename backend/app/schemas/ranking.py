"""Ranking schemas."""

from typing import Optional, List, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from decimal import Decimal


class RankRequest(BaseModel):
    """Rank hospitals for incident."""

    expected_state_version: int
    location_ref: str = Field(..., min_length=1, max_length=200)
    restriction_version: Optional[str] = None  # Route restriction snapshot version
    model_config = ConfigDict(extra="forbid")


class RankedFacility(BaseModel):
    """Ranked facility with ETT and explanation."""

    facility_id: UUID
    facility_name: str
    travel_minutes: int
    travel_distance_meters: int
    route_geometry_ref: Optional[str] = None
    route_source: str
    route_observed_at: datetime
    data_quality: str  # HIGH, MEDIUM, LOW, UNKNOWN
    p_arrival: Optional[float] = None  # Admin/explanation only
    door_minutes: int
    success_minutes: Optional[int] = None
    failure_minutes: Optional[int] = None
    ett_minutes: Optional[int] = None
    fallback_facility_id: Optional[UUID] = None
    status: str  # PRIMARY, ALTERNATE, EXCLUDED
    exclusion_codes: List[str] = []
    policy_version: str
    ruleset_version: str
    model_config = ConfigDict(extra="forbid")


class ExcludedFacility(BaseModel):
    """Excluded facility with reason."""

    facility_id: UUID
    facility_name: str
    exclusion_codes: List[str]
    model_config = ConfigDict(extra="forbid")


class RankResponse(BaseModel):
    """Rank response with snapshot."""

    rank_snapshot_id: UUID
    incident_id: UUID
    destination_revision: int
    ranked: List[RankedFacility]
    excluded: List[ExcludedFacility]
    computed_at: datetime
    model_config = ConfigDict(extra="forbid")


class RankSnapshotResponse(BaseModel):
    """Full rank snapshot response."""

    id: UUID
    incident_id: UUID
    destination_revision: int
    input_version_refs: Dict[str, Any]
    ruleset_version: str
    policy_version: str
    ranked: List[RankedFacility]
    excluded: List[ExcludedFacility]
    computed_at: datetime
    model_config = ConfigDict(extra="forbid", from_attributes=True)