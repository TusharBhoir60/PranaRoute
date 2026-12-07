"""API schemas package."""

from app.schemas.auth import LoginRequest, LoginResponse, TokenData, UserResponse
from app.schemas.incident import (
    IncidentCreate,
    IncidentResponse,
    IncidentIntakeRequest,
    IncidentEnRouteRequest,
    IncidentDestinationRequest,
    IncidentVitalsRequest,
    IncidentArriveRequest,
    IncidentHandoverRequest,
    IncidentCancelRequest,
)
from app.schemas.ranking import RankRequest, RankResponse, RankSnapshotResponse, RankedFacility, ExcludedFacility
from app.schemas.request import RequestCreate, RequestResponse, RequestAcceptRequest, RequestRejectRequest
from app.schemas.hold import HoldResponse, HoldRenewRequest, HoldReleaseRequest
from app.schemas.hospital import HospitalResponse, ReadinessReportRequest, ReadinessReportResponse
from app.schemas.events import EventResponse, EventsListResponse
from app.schemas.common import ErrorResponse, DemoModeResponse, PaginatedResponse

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