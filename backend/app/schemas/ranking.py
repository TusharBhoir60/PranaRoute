"""Ranking schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RankRequest(BaseModel):
    """Rank hospitals for incident."""

    expected_state_version: int
    location_ref: str = Field(..., min_length=1, max_length=200)
    restriction_version: str | None = None  # Route restriction snapshot version
    model_config = ConfigDict(extra="forbid")


class RankedFacility(BaseModel):
    """Ranked facility with ETT and explanation."""

    facility_id: UUID
    facility_name: str
    travel_minutes: int
    travel_distance_meters: int
    route_geometry_ref: str | None = None
    route_source: str
    route_observed_at: datetime
    route_restriction_version: str | None = None
    readiness_observed_at: datetime | None = None
    readiness_source: str | None = None
    data_quality: str  # HIGH, MEDIUM, LOW, UNKNOWN
    p_arrival: float | None = None  # Admin/explanation only
    door_minutes: int
    success_minutes: int | None = None
    failure_minutes: int | None = None
    ett_minutes: float | None = None
    fallback_facility_id: UUID | None = None
    status: str  # PRIMARY, ALTERNATE, EXCLUDED
    exclusion_codes: list[str] = []
    policy_version: str
    ruleset_version: str
    model_config = ConfigDict(extra="forbid")


class ExcludedFacility(BaseModel):
    """Excluded facility with reason."""

    facility_id: UUID
    facility_name: str
    exclusion_codes: list[str]
    model_config = ConfigDict(extra="forbid")


class RankResponse(BaseModel):
    """Rank response with snapshot."""

    rank_snapshot_id: UUID
    incident_id: UUID
    destination_revision: int
    ranked: list[RankedFacility]
    excluded: list[ExcludedFacility]
    computed_at: datetime
    fallback: str | None = None
    model_config = ConfigDict(extra="forbid")


class RankSnapshotResponse(BaseModel):
    """Full rank snapshot response."""

    id: UUID
    incident_id: UUID
    destination_revision: int
    input_version_refs: dict[str, Any]
    ruleset_version: str
    policy_version: str
    ranked: list[RankedFacility]
    excluded: list[ExcludedFacility]
    computed_at: datetime
    model_config = ConfigDict(extra="forbid", from_attributes=True)
