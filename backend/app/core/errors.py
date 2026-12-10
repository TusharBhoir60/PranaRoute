"""Error handling and exception classes."""

from typing import Any

import structlog
from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.core.config import settings

logger = structlog.get_logger()


class ErrorCode:
    """Standard error codes."""

    # Auth
    UNAUTHENTICATED = "UNAUTHENTICATED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"

    # Validation
    INVALID_INPUT = "INVALID_INPUT"
    MISSING_PRECONDITION = "MISSING_PRECONDITION"

    # State conflicts
    STALE_VERSION = "STALE_VERSION"
    REQUEST_EXPIRED = "REQUEST_EXPIRED"
    HOLD_EXPIRED = "HOLD_EXPIRED"
    CAPACITY_CONFLICT = "CAPACITY_CONFLICT"
    INVALID_TRANSITION = "INVALID_TRANSITION"
    IDEMPOTENCY_MISMATCH = "IDEMPOTENCY_MISMATCH"

    # Rate limiting
    RATE_LIMITED = "RATE_LIMITED"

    # Server
    DATABASE_UNAVAILABLE = "DATABASE_UNAVAILABLE"
    TRANSIENT_FAILURE = "TRANSIENT_FAILURE"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"


class ErrorDetail(BaseModel):
    """Error detail model."""

    code: str = Field(..., description="Machine-readable error code")
    message: str = Field(..., description="Human-readable error message")
    correlation_id: str = Field(..., description="Request correlation ID for debugging")
    retryable: bool = Field(default=False, description="Whether the operation can be retried")
    details: dict[str, Any] | None = Field(default=None, description="Additional error details")


class ErrorResponse(BaseModel):
    """Standard error response envelope."""

    error: ErrorDetail
    demo_mode: bool = True


class PranaRouteException(Exception):
    """Base exception for PranaRoute errors."""

    def __init__(
        self,
        code: str,
        message: str,
        retryable: bool = False,
        details: dict[str, Any] | None = None,
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ):
        self.code = code
        self.message = message
        self.retryable = retryable
        self.details = details
        self.status_code = status_code
        super().__init__(message)


class UnauthenticatedError(PranaRouteException):
    def __init__(self, message: str = "Authentication required", correlation_id: str = ""):
        super().__init__(
            code=ErrorCode.UNAUTHENTICATED,
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
        self.correlation_id = correlation_id


class ForbiddenError(PranaRouteException):
    def __init__(self, message: str = "Access denied", correlation_id: str = ""):
        super().__init__(
            code=ErrorCode.FORBIDDEN,
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
        )
        self.correlation_id = correlation_id


class NotFoundError(PranaRouteException):
    def __init__(self, message: str = "Resource not found", correlation_id: str = ""):
        super().__init__(
            code=ErrorCode.NOT_FOUND,
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
        )
        self.correlation_id = correlation_id


class InvalidInputError(PranaRouteException):
    def __init__(
        self,
        message: str = "Invalid input",
        details: dict[str, Any] | None = None,
        correlation_id: str = "",
    ):
        super().__init__(
            code=ErrorCode.INVALID_INPUT,
            message=message,
            details=details,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
        self.correlation_id = correlation_id


class MissingPreconditionError(PranaRouteException):
    def __init__(self, message: str = "Missing required precondition", correlation_id: str = ""):
        super().__init__(
            code=ErrorCode.MISSING_PRECONDITION,
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
        self.correlation_id = correlation_id


class StaleVersionError(PranaRouteException):
    def __init__(
        self, message: str = "State version mismatch, please refresh", correlation_id: str = ""
    ):
        super().__init__(
            code=ErrorCode.STALE_VERSION,
            message=message,
            retryable=True,
            status_code=status.HTTP_409_CONFLICT,
        )
        self.correlation_id = correlation_id


class RequestExpiredError(PranaRouteException):
    def __init__(self, message: str = "Request has expired", correlation_id: str = ""):
        super().__init__(
            code=ErrorCode.REQUEST_EXPIRED,
            message=message,
            status_code=status.HTTP_409_CONFLICT,
        )
        self.correlation_id = correlation_id


class HoldExpiredError(PranaRouteException):
    def __init__(self, message: str = "Hold has expired", correlation_id: str = ""):
        super().__init__(
            code=ErrorCode.HOLD_EXPIRED,
            message=message,
            status_code=status.HTTP_409_CONFLICT,
        )
        self.correlation_id = correlation_id


class CapacityConflictError(PranaRouteException):
    def __init__(
        self,
        message: str = "The requested resource bundle is no longer available",
        correlation_id: str = "",
    ):
        super().__init__(
            code=ErrorCode.CAPACITY_CONFLICT,
            message=message,
            status_code=status.HTTP_409_CONFLICT,
        )
        self.correlation_id = correlation_id


class InvalidTransitionError(PranaRouteException):
    def __init__(self, message: str = "Invalid state transition", correlation_id: str = ""):
        super().__init__(
            code=ErrorCode.INVALID_TRANSITION,
            message=message,
            status_code=status.HTTP_409_CONFLICT,
        )
        self.correlation_id = correlation_id


class IdempotencyMismatchError(PranaRouteException):
    def __init__(self, message: str = "Idempotency key mismatch", correlation_id: str = ""):
        super().__init__(
            code=ErrorCode.IDEMPOTENCY_MISMATCH,
            message=message,
            status_code=status.HTTP_409_CONFLICT,
        )
        self.correlation_id = correlation_id


class RateLimitedError(PranaRouteException):
    def __init__(
        self, message: str = "Rate limited", retry_after: int = 60, correlation_id: str = ""
    ):
        super().__init__(
            code=ErrorCode.RATE_LIMITED,
            message=message,
            retryable=True,
            details={"retry_after": retry_after},
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )
        self.correlation_id = correlation_id


class DatabaseUnavailableError(PranaRouteException):
    def __init__(self, message: str = "Database temporarily unavailable", correlation_id: str = ""):
        super().__init__(
            code=ErrorCode.DATABASE_UNAVAILABLE,
            message=message,
            retryable=True,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
        self.correlation_id = correlation_id


class TransientFailureError(PranaRouteException):
    def __init__(self, message: str = "Transient failure, please retry", correlation_id: str = ""):
        super().__init__(
            code=ErrorCode.TRANSIENT_FAILURE,
            message=message,
            retryable=True,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
        self.correlation_id = correlation_id


async def pranaroute_exception_handler(request: Request, exc: PranaRouteException) -> JSONResponse:
    """Handle PranaRoute exceptions."""
    correlation_id = getattr(
        exc, "correlation_id", request.headers.get("X-Correlation-ID", "unknown")
    )

    error_detail = ErrorDetail(
        code=exc.code,
        message=exc.message,
        correlation_id=correlation_id,
        retryable=exc.retryable,
        details=exc.details,
    )

    response = ErrorResponse(error=error_detail, demo_mode=settings.demo_mode)
    headers = {"X-Correlation-ID": correlation_id}
    if exc.details and exc.details.get("retry_after") is not None:
        headers["Retry-After"] = str(exc.details["retry_after"])
    return JSONResponse(
        status_code=exc.status_code,
        content=response.model_dump(),
        headers=headers,
    )


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Handle FastAPI HTTP exceptions."""
    correlation_id = request.headers.get("X-Correlation-ID", "unknown")

    # Map status codes to error codes
    code_map = {
        401: ErrorCode.UNAUTHENTICATED,
        403: ErrorCode.FORBIDDEN,
        404: ErrorCode.NOT_FOUND,
        409: ErrorCode.INVALID_TRANSITION,
        422: ErrorCode.INVALID_INPUT,
        429: ErrorCode.RATE_LIMITED,
        503: ErrorCode.SERVICE_UNAVAILABLE,
    }

    error_detail = ErrorDetail(
        code=code_map.get(exc.status_code, "HTTP_ERROR"),
        message=exc.detail if isinstance(exc.detail, str) else "Request failed",
        correlation_id=correlation_id,
        retryable=exc.status_code in (409, 429, 503),
    )

    response = ErrorResponse(error=error_detail, demo_mode=settings.demo_mode)
    return JSONResponse(
        status_code=exc.status_code,
        content=response.model_dump(),
        headers={"X-Correlation-ID": correlation_id},
    )


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle unexpected exceptions."""
    correlation_id = getattr(request.state, "correlation_id", "unknown")
    logger.error(
        "Unhandled exception", correlation_id=correlation_id, error_type=type(exc).__name__
    )

    error_detail = ErrorDetail(
        code=ErrorCode.TRANSIENT_FAILURE,
        message="An unexpected error occurred",
        correlation_id=correlation_id,
        retryable=True,
    )

    response = ErrorResponse(error=error_detail, demo_mode=settings.demo_mode)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=response.model_dump(),
        headers={"X-Correlation-ID": correlation_id},
    )
