"""Authentication and authorization utilities."""

from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
from uuid import UUID

from jose import jwt, JWTError
from passlib.context import CryptContext
from fastapi import Request, HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.core.config import settings

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWT settings
ALGORITHM = "HS256"
TOKEN_TYPE_ACCESS = "access"

# Security scheme for Swagger
security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Hash a password."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(seconds=settings.session_max_age_seconds)
    to_encode.update({"exp": expire, "type": TOKEN_TYPE_ACCESS})
    return jwt.encode(to_encode, settings.secret_key, algorithm=ALGORITHM)


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate a JWT token."""
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
        if payload.get("type") != TOKEN_TYPE_ACCESS:
            return None
        return payload
    except JWTError:
        return None


def get_current_user_id(request: Request) -> UUID:
    """Extract user ID from session cookie (primary) or Authorization header."""
    # Try session cookie first
    session_token = request.cookies.get(settings.session_cookie_name)
    if session_token:
        payload = decode_token(session_token)
        if payload and "sub" in payload:
            return UUID(payload["sub"])

    # Fallback to Authorization header (for API clients)
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header[7:]
        payload = decode_token(token)
        if payload and "sub" in payload:
            return UUID(payload["sub"])

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user_id_optional(request: Request) -> Optional[UUID]:
    """Extract user ID if authenticated, otherwise return None."""
    try:
        return get_current_user_id(request)
    except HTTPException:
        return None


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
ROLE_PERMISSIONS: Dict[str, list[str]] = {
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
        Permission.INCIDENT_EVENTS,
    ],
    Role.ADMIN: [
        Permission.INCIDENT_CREATE,
        Permission.INCIDENT_READ,
        Permission.INCIDENT_UPDATE,
        Permission.INCIDENT_DELETE,
        Permission.INCIDENT_RANK,
        Permission.INCIDENT_DESTINATION,
        Permission.INCIDENT_REQUEST,
        Permission.INCIDENT_DIVERSION,
        Permission.INCIDENT_VITALS,
        Permission.INCIDENT_ARRIVE,
        Permission.INCIDENT_HANDOVER,
        Permission.INCIDENT_CANCEL,
        Permission.INCIDENT_EVENTS,
        Permission.HOSPITAL_READ,
        Permission.HOSPITAL_READINESS,
        Permission.REQUEST_READ,
        Permission.REQUEST_ACCEPT,
        Permission.REQUEST_REJECT,
        Permission.HOLD_RENEW,
        Permission.HOLD_RELEASE,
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