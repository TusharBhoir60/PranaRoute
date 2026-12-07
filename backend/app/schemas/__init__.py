"""API schemas package."""

from app.schemas.auth import LoginRequest, LoginResponse, TokenData, UserResponse
from app.schemas.common import DemoModeResponse, ErrorResponse, PaginatedResponse
from app.schemas.events import EventResponse, EventsListResponse
from app.schemas.hold import HoldReleaseRequest, HoldRenewRequest, HoldResponse
from app.schemas.hospital import HospitalResponse, ReadinessReportRequest, ReadinessReportResponse
from app.schemas.incident import (
    IncidentArriveRequest,
    IncidentCancelRequest,
    IncidentCreate,
    IncidentDestinationRequest,
    IncidentEnRouteRequest,
    IncidentHandoverRequest,
    IncidentIntakeRequest,
    IncidentResponse,
    IncidentVitalsRequest,
)
from app.schemas.ranking import (
    ExcludedFacility,
    RankedFacility,
    RankRequest,
    RankResponse,
    RankSnapshotResponse,
)
from app.schemas.request import (
    RequestAcceptRequest,
    RequestCreate,
    RequestRejectRequest,
    RequestResponse,
)

__all__ = [
    # Auth
    "LoginRequest",
    "LoginResponse",
    "TokenData",
    "UserResponse",
    # Incident
    "IncidentCreate",
    "IncidentResponse",
    "IncidentIntakeRequest",
    "IncidentEnRouteRequest",
    "IncidentDestinationRequest",
    "IncidentVitalsRequest",
    "IncidentArriveRequest",
    "IncidentHandoverRequest",
    "IncidentCancelRequest",
    # Ranking
    "RankRequest",
    "RankResponse",
    "RankSnapshotResponse",
    "RankedFacility",
    "ExcludedFacility",
    # Request
    "RequestCreate",
    "RequestResponse",
    "RequestAcceptRequest",
    "RequestRejectRequest",
    # Hold
    "HoldResponse",
    "HoldRenewRequest",
    "HoldReleaseRequest",
    # Hospital
    "HospitalResponse",
    "ReadinessReportRequest",
    "ReadinessReportResponse",
    # Events
    "EventResponse",
    "EventsListResponse",
    # Common
    "ErrorResponse",
    "DemoModeResponse",
    "PaginatedResponse",
]
