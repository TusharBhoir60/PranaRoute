"""Authentication and authorization utilities."""

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

import bcrypt
from fastapi import HTTPException, Request, Response, status
from fastapi.security import HTTPBearer
from jose import JWTError, jwt

from app.core.config import settings

# Password hashing.
# We use the `bcrypt` library directly instead of `passlib`: passlib 1.7.4 is
# unmaintained and its bcrypt backend probes the C library with a >72 byte
# secret during backend detection, which raises on bcrypt >= 4.1.
# bcrypt itself only uses the first 72 bytes of the password, so we truncate
# explicitly and keep the same behaviour.
BCRYPT_MAX_PASSWORD_BYTES = 72
BCRYPT_ROUNDS = 12

# JWT settings
ALGORITHM = "HS256"
TOKEN_TYPE_ACCESS = "access"

# CSRF settings
CSRF_TOKEN_LENGTH = 32
CSRF_COOKIE_NAME = "pranaroute_csrf"

# Security scheme for Swagger
security = HTTPBearer(auto_error=False)


def _password_bytes(password: str) -> bytes:
    """Encode a password, truncated to bcrypt's 72 byte limit."""
    return password.encode("utf-8")[:BCRYPT_MAX_PASSWORD_BYTES]


def hash_password(password: str) -> str:
    """Hash a password with bcrypt."""
    return bcrypt.hashpw(
        _password_bytes(password),
        bcrypt.gensalt(rounds=BCRYPT_ROUNDS),
    ).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its bcrypt hash."""
    try:
        return bcrypt.checkpw(_password_bytes(plain_password), hashed_password.encode("utf-8"))
    except (ValueError, TypeError):
        # Malformed hash or unsupported hash format -> authentication fails.
        return False


def create_access_token(data: dict[str, Any], expires_delta: timedelta | None = None) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(seconds=settings.session_max_age_seconds)
    to_encode.update({"exp": expire, "type": TOKEN_TYPE_ACCESS, "jti": str(uuid4())})
    return jwt.encode(to_encode, settings.secret_key, algorithm=ALGORITHM)


def decode_token(token: str) -> dict[str, Any] | None:
    """Decode and validate a JWT token."""
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
        if payload.get("type") != TOKEN_TYPE_ACCESS:
            return None
        return payload
    except JWTError:
        return None


def decode_auth_context_from_token(token: str) -> tuple[UUID, dict[str, Any]]:
    """Extract user ID and claims from a JWT token string."""
    payload = decode_token(token)
    if payload and isinstance(payload.get("sub"), str):
        try:
            return UUID(payload["sub"]), payload
        except ValueError:
            pass
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid token",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_auth_context(request: Request) -> tuple[UUID, dict[str, Any]]:
    """Extract user ID and token claims from Authorization header (primary) or cookie."""
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        try:
            return decode_auth_context_from_token(auth_header[7:])
        except HTTPException:
            pass

    session_token = request.cookies.get(settings.session_cookie_name)
    if session_token:
        return decode_auth_context_from_token(session_token)

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user_id(request: Request) -> UUID:
    """Extract user ID from Authorization header (primary) or session cookie (fallback)."""
    user_id, _ = get_current_auth_context(request)
    return user_id


def get_current_user_id_optional(request: Request) -> UUID | None:
    """Extract user ID if authenticated, otherwise return None."""
    try:
        return get_current_user_id(request)
    except HTTPException:
        return None


def get_current_user_id_from_token(token: str) -> UUID:
    """Extract user ID from a JWT token string (for WebSocket auth)."""
    user_id, _ = decode_auth_context_from_token(token)
    return user_id


# Role constants
class Role:
    CREW = "CREW"
    DISPATCH = "DISPATCH"
    HOSPITAL = "HOSPITAL"
    ADMIN = "ADMIN"

    @classmethod
    def all(cls) -> list[str]:
        return [cls.CREW, cls.DISPATCH, cls.HOSPITAL, cls.ADMIN]

    @classmethod
    def clinical(cls) -> list[str]:
        return [cls.CREW, cls.DISPATCH, cls.HOSPITAL]


class Permission:
    """Permission constants for object-level authorization."""

    INCIDENT_CREATE = "incident:create"
    INCIDENT_READ = "incident:read"
    INCIDENT_UPDATE = "incident:update"
    INCIDENT_DELETE = "incident:delete"
    INCIDENT_RANK = "incident:rank"
    INCIDENT_DESTINATION = "incident:destination"
    INCIDENT_REQUEST = "incident:request"
    INCIDENT_DIVERSION = "incident:diversion"
    INCIDENT_VITALS = "incident:vitals"
    INCIDENT_ARRIVE = "incident:arrive"
    INCIDENT_HANDOVER = "incident:handover"
    INCIDENT_CANCEL = "incident:cancel"
    INCIDENT_EVENTS = "incident:events"

    HOSPITAL_READ = "hospital:read"
    HOSPITAL_READINESS = "hospital:readiness"

    REQUEST_READ = "request:read"
    REQUEST_ACCEPT = "request:accept"
    REQUEST_REJECT = "request:reject"

    HOLD_RENEW = "hold:renew"
    HOLD_RELEASE = "hold:release"

    ADMIN_RESET = "admin:reset"
    ADMIN_SIMULATION = "admin:simulation"


# Role-Permission mapping (simplified for demo)
ROLE_PERMISSIONS: dict[str, list[str]] = {
    Role.CREW: [
        Permission.INCIDENT_CREATE,
        Permission.INCIDENT_READ,
        Permission.INCIDENT_UPDATE,
        Permission.INCIDENT_RANK,
        Permission.INCIDENT_DESTINATION,
        Permission.INCIDENT_REQUEST,
        Permission.INCIDENT_DIVERSION,
        Permission.INCIDENT_VITALS,
        Permission.INCIDENT_ARRIVE,
        Permission.INCIDENT_CANCEL,
        Permission.INCIDENT_EVENTS,
        Permission.HOSPITAL_READ,
        Permission.REQUEST_READ,
        Permission.HOLD_RELEASE,
    ],
    Role.DISPATCH: [
        Permission.INCIDENT_CREATE,
        Permission.INCIDENT_READ,
        Permission.INCIDENT_UPDATE,
        Permission.INCIDENT_RANK,
        Permission.INCIDENT_REQUEST,
        Permission.INCIDENT_DIVERSION,
        Permission.INCIDENT_CANCEL,
        Permission.INCIDENT_EVENTS,
        Permission.HOSPITAL_READ,
        Permission.REQUEST_READ,
    ],
    Role.HOSPITAL: [
        Permission.INCIDENT_READ,
        Permission.HOSPITAL_READ,
        Permission.HOSPITAL_READINESS,
        Permission.REQUEST_READ,
        Permission.REQUEST_ACCEPT,
        Permission.REQUEST_REJECT,
        Permission.HOLD_RENEW,
        Permission.HOLD_RELEASE,
        Permission.INCIDENT_HANDOVER,
    ],
    Role.ADMIN: [
        Permission.HOSPITAL_READ,
        Permission.ADMIN_RESET,
        Permission.ADMIN_SIMULATION,
    ],
}


def has_permission(role: str, permission: str) -> bool:
    """Check if a role has a permission."""
    return permission in ROLE_PERMISSIONS.get(role, [])


def require_permission(permission: str):
    """Dependency that requires a specific permission."""

    async def checker(request: Request) -> UUID:
        user_id = get_current_user_id(request)
        # Role check would be done by fetching user from DB
        # For now, we rely on the endpoint to check object-level permissions
        return user_id

    return checker


def generate_csrf_token() -> str:
    """Generate a secure CSRF token."""
    return secrets.token_urlsafe(CSRF_TOKEN_LENGTH)


def secure_session_cookies() -> bool:
    return settings.app_env in {"staging", "production"}


def set_csrf_cookie(response: Response, token: str, max_age: int | None = None) -> None:
    """Set CSRF token cookie (accessible to JavaScript for double-submit pattern)."""
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=token,
        httponly=False,  # JavaScript needs to read this for double-submit
        secure=secure_session_cookies(),
        samesite="lax",
        max_age=settings.session_max_age_seconds if max_age is None else max_age,
        path="/",
    )


def set_session_cookies(response: Response, token: str, expires_in: int) -> None:
    """Set host-only session cookie and companion double-submit CSRF cookie."""
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        httponly=True,
        secure=secure_session_cookies(),
        samesite="lax",
        max_age=expires_in,
        path="/",
    )
    set_csrf_cookie(response, generate_csrf_token(), max_age=expires_in)


def clear_csrf_cookie(response: Response) -> None:
    """Clear CSRF token cookie."""
    response.delete_cookie(
        CSRF_COOKIE_NAME,
        path="/",
        secure=secure_session_cookies(),
        samesite="lax",
    )


def require_allowed_http_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is not None and origin not in settings.allowed_origins:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid origin")


def validate_csrf_token(request: Request) -> bool:
    """Validate CSRF token from cookie and header (double-submit pattern).

    Returns True if valid, False otherwise.
    """
    # Get token from cookie
    cookie_token = request.cookies.get(CSRF_COOKIE_NAME)
    if not cookie_token:
        return False

    # Get token from header
    header_token = request.headers.get("X-CSRF-Token")
    if not header_token:
        return False

    # Compare tokens (constant-time comparison not strictly needed for CSRF but good practice)
    return secrets.compare_digest(cookie_token.encode(), header_token.encode())


def require_csrf_token(request: Request) -> None:
    """Dependency that validates CSRF token for state-changing requests.

    Raises HTTPException 403 if CSRF token is missing or invalid.
    """
    require_allowed_http_origin(request)
    if not validate_csrf_token(request):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing CSRF token",
        )
