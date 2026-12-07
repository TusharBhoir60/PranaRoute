"""Common schema definitions."""

from typing import Any, Generic, Optional, TypeVar
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime


class DemoModeResponse(BaseModel):
    """Base response with demo mode indicator."""

    demo_mode: bool = True
    model_config = ConfigDict(extra="forbid")


class ErrorResponse(BaseModel):
    """Error response envelope."""

    error: "ErrorDetail"
    demo_mode: bool = True
    model_config = ConfigDict(extra="forbid")


class ErrorDetail(BaseModel):
    """Error detail."""

    code: str
    message: str
    correlation_id: str
    retryable: bool = False
    details: Optional[dict] = None
    model_config = ConfigDict(extra="forbid")


T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Paginated response."""

    items: list[T]
    total: int
    page: int
    page_size: int
    has_next: bool
    model_config = ConfigDict(extra="forbid")