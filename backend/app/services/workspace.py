"""Ephemeral isolated public demo workspaces, rate limiting, and cleanup."""

import logging
import re
import secrets
import time
from collections import deque
from datetime import timedelta

from fastapi import Request
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.cli.seed import (
    SYNTHETIC_CREW_LABELS,
    ensure_workspace_facilities_and_crews,
    load_synthetic_facilities,
)
from app.core.auth import create_access_token
from app.core.clock import get_server_time_utc
from app.core.config import settings
from app.core.errors import (
    ForbiddenError,
    InvalidInputError,
    RateLimitedError,
    UnauthenticatedError,
)
from app.models.coordination import Hold, HoldAllocation
from app.models.coordination import Request as HospitalRequest
from app.models.events import Audit, IdempotencyRecord
from app.models.facility import Facility
from app.models.incident import Incident
from app.models.user import Crew, CrewMember, DemoWorkspace, User, UserRole
from app.schemas.auth import (
    DemoFacilityOption,
    DemoOptionsResponse,
    DemoSessionCreateRequest,
    LoginResponse,
)
from app.services.auth import AuthService

logger = logging.getLogger(__name__)

# Crockford-inspired unambiguous uppercase alphabet (32 symbols -> 60 bits per 12-char code).
_JOIN_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
_JOIN_CODE_LENGTH = 12
NON_LOGINABLE_PASSWORD_HASH = "!"


class SlidingWindowRateLimiter:
    """In-memory bounded sliding-window rate limiter compatible with single-worker free hosting."""

    def __init__(self, max_keys: int = 4096):
        self._max_keys = max_keys
        self._buckets: dict[tuple[str, str], deque[float]] = {}

    def consume(
        self, bucket: str, key: str, limit: int, window_seconds: int, *, now: float | None = None
    ) -> int | None:
        """Record an attempt or return Retry-After seconds if rate limit exceeded."""
        current = time.monotonic() if now is None else now
        cutoff = current - window_seconds
        bucket_key = (bucket, key)
        events = self._buckets.get(bucket_key)
        if events is None:
            if len(self._buckets) >= self._max_keys:
                self._evict_oldest(cutoff)
            events = deque()
            self._buckets[bucket_key] = events

        while events and events[0] <= cutoff:
            events.popleft()

        if len(events) >= limit:
            retry_after = max(1, int(events[0] + window_seconds - current) + 1)
            return retry_after

        events.append(current)
        return None

    def _evict_oldest(self, cutoff: float) -> None:
        stale = [k for k, q in self._buckets.items() if not q or q[-1] <= cutoff]
        for k in stale:
            del self._buckets[k]
        while len(self._buckets) >= self._max_keys:
            oldest_key = next(iter(self._buckets))
            del self._buckets[oldest_key]

    def reset(self) -> None:
        self._buckets.clear()


public_demo_rate_limiter = SlidingWindowRateLimiter()


def client_rate_limit_key(request: Request) -> str:
    """Derive bounded client identifier from forwarded IP or socket host."""
    forwarded = request.headers.get("x-forwarded-for", "")
    candidate = forwarded.split(",")[0].strip() if forwarded else ""
    if not candidate and request.client:
        candidate = request.client.host
    return (candidate or "unknown")[:64]


def generate_workspace_join_code() -> str:
    """Generate a high-entropy formatted workspace join code (XXXX-XXXX-XXXX)."""
    raw = "".join(secrets.choice(_JOIN_CODE_ALPHABET) for _ in range(_JOIN_CODE_LENGTH))
    return f"{raw[:4]}-{raw[4:8]}-{raw[8:]}"


def normalize_join_code(raw_code: str) -> str:
    """Normalize user-provided join codes, rejecting malformed values uniformly."""
    cleaned = re.sub(r"[^A-Z0-9]", "", raw_code.upper())
    if len(cleaned) != _JOIN_CODE_LENGTH or any(ch not in _JOIN_CODE_ALPHABET for ch in cleaned):
        raise UnauthenticatedError("Invalid or expired demo workspace code")
    return f"{cleaned[:4]}-{cleaned[4:8]}-{cleaned[8:]}"


async def cleanup_expired_demo_workspaces(session: AsyncSession, *, limit: int = 20) -> int:
    """Safely purge expired or deactivated public demo workspaces without touching private rows."""
    server_time = await get_server_time_utc(session)
    workspace_ids = list(
        await session.scalars(
            select(DemoWorkspace.id)
            .where((DemoWorkspace.expires_at <= server_time) | (DemoWorkspace.active.is_(False)))
            .order_by(DemoWorkspace.expires_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    )
    if not workspace_ids:
        return 0

    incident_ids_subq = select(Incident.id).where(Incident.workspace_id.in_(workspace_ids))
    hold_ids_subq = select(Hold.id).where(Hold.incident_id.in_(incident_ids_subq))
    user_ids_subq = select(User.id).where(
        User.workspace_id.in_(workspace_ids), User.is_public_demo.is_(True)
    )

    # Bottom-up deletion respecting RESTRICT foreign keys in holds/requests/incidents/users.
    await session.execute(delete(HoldAllocation).where(HoldAllocation.hold_id.in_(hold_ids_subq)))
    await session.execute(delete(Hold).where(Hold.incident_id.in_(incident_ids_subq)))
    await session.execute(
        delete(HospitalRequest).where(HospitalRequest.incident_id.in_(incident_ids_subq))
    )
    await session.execute(delete(Incident).where(Incident.workspace_id.in_(workspace_ids)))
    await session.execute(
        delete(IdempotencyRecord).where(IdempotencyRecord.actor_id.in_(user_ids_subq))
    )
    await session.execute(
        update(Audit).where(Audit.actor_id.in_(user_ids_subq)).values(actor_id=None)
    )
    await session.execute(
        delete(User).where(User.workspace_id.in_(workspace_ids), User.is_public_demo.is_(True))
    )
    await session.execute(delete(Crew).where(Crew.workspace_id.in_(workspace_ids)))
    await session.execute(delete(Facility).where(Facility.workspace_id.in_(workspace_ids)))
    await session.execute(delete(DemoWorkspace).where(DemoWorkspace.id.in_(workspace_ids)))
    await session.flush()
    return len(workspace_ids)


class DemoWorkspaceService:
    """Create and join isolated ephemeral public demo workspaces."""

    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def get_demo_options() -> DemoOptionsResponse:
        facilities = load_synthetic_facilities()
        return DemoOptionsResponse(
            enabled=bool(settings.demo_mode and settings.public_demo_auth_enabled),
            roles=["CREW", "DISPATCH", "HOSPITAL"],
            facilities=[
                DemoFacilityOption(
                    fixture_key=row["fixture_key"],
                    display_name=row["display_name"],
                )
                for row in facilities
            ],
            crews=list(SYNTHETIC_CREW_LABELS),
            workspace_ttl_seconds=settings.public_demo_workspace_ttl_seconds,
        )

    async def start_demo_session(
        self,
        data: DemoSessionCreateRequest,
        *,
        client_key: str,
    ) -> LoginResponse:
        """Issue an ephemeral non-admin session scoped to a new or shared demo workspace."""
        if not settings.demo_mode or not settings.public_demo_auth_enabled:
            raise ForbiddenError("Public demo access is disabled")

        # Defense-in-depth beyond Pydantic Literal validation.
        if data.role not in ("CREW", "DISPATCH", "HOSPITAL"):
            raise ForbiddenError("Only Crew, Dispatch, or Hospital roles are permitted")

        rate_bucket = "join" if data.workspace_code else "create"
        rate_limit = (
            settings.public_demo_join_rate_limit
            if data.workspace_code
            else settings.public_demo_create_rate_limit
        )
        retry_after = public_demo_rate_limiter.consume(
            rate_bucket, client_key, rate_limit, settings.public_demo_rate_window_seconds
        )
        if retry_after is not None:
            raise RateLimitedError(
                "Too many public demo requests; please wait before trying again",
                retry_after=retry_after,
            )

        facilities = load_synthetic_facilities()
        fixture_keys = {row["fixture_key"] for row in facilities}
        target_fixture_key = data.facility_fixture_key or facilities[0]["fixture_key"]
        if data.role == "HOSPITAL":
            if target_fixture_key not in fixture_keys:
                raise InvalidInputError("Selected demo hospital was not found")
        elif data.facility_fixture_key is not None:
            raise InvalidInputError("Facility selection applies only to the Hospital role")

        target_crew_label = data.crew_label or SYNTHETIC_CREW_LABELS[0]
        if data.role == "CREW":
            if target_crew_label not in SYNTHETIC_CREW_LABELS:
                raise InvalidInputError("Selected demo crew unit was not found")
        elif data.crew_label is not None:
            raise InvalidInputError("Crew unit selection applies only to the Crew role")

        server_time = await get_server_time_utc(self.session)

        if data.workspace_code is None:
            total_count = (
                await self.session.scalar(select(func.count()).select_from(DemoWorkspace))
            ) or 0
            if total_count >= settings.public_demo_max_active_workspaces:
                await cleanup_expired_demo_workspaces(self.session, limit=25)

            active_count = (
                await self.session.scalar(
                    select(func.count())
                    .select_from(DemoWorkspace)
                    .where(
                        DemoWorkspace.active.is_(True),
                        DemoWorkspace.expires_at > server_time,
                    )
                )
            ) or 0
            if active_count >= settings.public_demo_max_active_workspaces:
                raise RateLimitedError(
                    "Active public demo workspace limit reached; join via code or retry shortly",
                    retry_after=60,
                )

            workspace = await self._create_workspace(server_time)
            crews_by_label, facilities_by_key = await ensure_workspace_facilities_and_crews(
                self.session, facilities, workspace_id=workspace.id
            )
        else:
            normalized_code = normalize_join_code(data.workspace_code)
            workspace = await self.session.scalar(
                select(DemoWorkspace)
                .where(
                    DemoWorkspace.join_code == normalized_code,
                    DemoWorkspace.active.is_(True),
                    DemoWorkspace.expires_at > server_time,
                )
                .with_for_update()
            )
            if not workspace:
                raise UnauthenticatedError("Invalid or expired demo workspace code")

            participant_count = (
                await self.session.scalar(
                    select(func.count()).select_from(User).where(User.workspace_id == workspace.id)
                )
            ) or 0
            if participant_count >= settings.public_demo_max_users_per_workspace:
                raise ForbiddenError("Demo workspace participant limit reached")

            workspace.last_active_at = server_time
            crews_by_label, facilities_by_key = await ensure_workspace_facilities_and_crews(
                self.session, facilities, workspace_id=workspace.id
            )

        role_enum = UserRole(data.role)
        facility_id = (
            facilities_by_key[target_fixture_key].id if role_enum == UserRole.HOSPITAL else None
        )
        ephemeral_user = User(
            login=f"demo_{data.role.lower()}_{secrets.token_hex(5)}",
            password_hash=NON_LOGINABLE_PASSWORD_HASH,
            role=role_enum,
            facility_id=facility_id,
            workspace_id=workspace.id,
            is_public_demo=True,
            active=True,
        )
        self.session.add(ephemeral_user)
        await self.session.flush()

        if role_enum == UserRole.CREW:
            crew_id = crews_by_label[target_crew_label]
            self.session.add(CrewMember(crew_id=crew_id, user_id=ephemeral_user.id, active=True))
            await self.session.flush()

        remaining_seconds = max(1, int((workspace.expires_at - server_time).total_seconds()))
        effective_ttl = min(settings.public_demo_session_max_age_seconds, remaining_seconds)
        access_token = create_access_token(
            {
                "sub": str(ephemeral_user.id),
                "role": ephemeral_user.role.value,
                "facility_id": str(ephemeral_user.facility_id)
                if ephemeral_user.facility_id
                else None,
                "workspace_id": str(workspace.id),
                "public_demo": True,
            },
            expires_delta=timedelta(seconds=effective_ttl),
        )
        user_payload = await AuthService(self.session).user_response(ephemeral_user)
        await self.session.commit()

        logger.info(
            "Issued public demo session workspace_id=%s role=%s joined=%s",
            workspace.id,
            role_enum.value,
            bool(data.workspace_code),
        )
        return LoginResponse(
            access_token=access_token,
            expires_in=effective_ttl,
            user=user_payload,
            demo_mode=settings.demo_mode,
        )

    async def _create_workspace(self, server_time) -> DemoWorkspace:
        expires_at = server_time + timedelta(seconds=settings.public_demo_workspace_ttl_seconds)
        for _ in range(3):
            candidate = DemoWorkspace(
                join_code=generate_workspace_join_code(),
                expires_at=expires_at,
                last_active_at=server_time,
                active=True,
            )
            try:
                async with self.session.begin_nested():
                    self.session.add(candidate)
                    await self.session.flush()
                return candidate
            except IntegrityError:
                continue
        raise RuntimeError("Could not allocate unique demo workspace code")
