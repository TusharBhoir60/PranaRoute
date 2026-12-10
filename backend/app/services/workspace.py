"""Ephemeral isolated public demo workspaces, rate limiting, and cleanup."""

import ipaddress
import logging
import re
import secrets
import time
from collections import deque
from datetime import timedelta
from uuid import UUID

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
# Transaction-scoped advisory lock key pair serializing new public workspace creation.
_WORKSPACE_CREATE_LOCK_CLASS = 0x5052414E
_WORKSPACE_CREATE_LOCK_ID = 0x44454D4F


class SlidingWindowRateLimiter:
    """In-memory bounded sliding-window rate limiter compatible with single-worker free hosting."""

    def __init__(self, max_keys: int = 4096):
        self._max_keys = max_keys
        self._buckets: dict[tuple[str, str], deque[float]] = {}

    def _prepare_bucket(
        self, bucket: str, key: str, window_seconds: int, current: float
    ) -> deque[float]:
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
        return events

    def consume(
        self, bucket: str, key: str, limit: int, window_seconds: int, *, now: float | None = None
    ) -> int | None:
        """Record an attempt or return Retry-After seconds if rate limit exceeded."""
        return self.consume_many(((bucket, key, limit, window_seconds),), now=now)

    def consume_many(
        self,
        checks: tuple[tuple[str, str, int, int], ...],
        *,
        now: float | None = None,
    ) -> int | None:
        """Atomically check multiple limits before recording so rejected calls never starve peers."""
        current = time.monotonic() if now is None else now
        resolved: list[deque[float]] = []
        max_retry: int | None = None
        for bucket, key, limit, window_seconds in checks:
            events = self._prepare_bucket(bucket, key, window_seconds, current)
            resolved.append(events)
            if len(events) >= limit:
                retry_after = max(1, int(events[0] + window_seconds - current) + 1)
                max_retry = retry_after if max_retry is None else max(max_retry, retry_after)

        if max_retry is not None:
            return max_retry

        for events in resolved:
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


def _parse_ip(raw: str | None) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    if not raw:
        return None
    cleaned = raw.strip().strip("[]")
    if not cleaned:
        return None
    try:
        parsed = ipaddress.ip_address(cleaned)
    except ValueError:
        return None
    if isinstance(parsed, ipaddress.IPv6Address) and parsed.ipv4_mapped is not None:
        return parsed.ipv4_mapped
    return parsed


def _is_trusted_proxy(
    ip: ipaddress.IPv4Address | ipaddress.IPv6Address,
    networks: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...],
) -> bool:
    return any(ip in net for net in networks if ip.version == net.version)


def client_rate_limit_key(request: Request) -> str:
    """Resolve client IP safely from the socket peer and trusted proxy hops right-to-left."""
    peer = _parse_ip(request.client.host if request.client else None)
    if peer is None:
        return "unknown"

    if not settings.trust_proxy_headers:
        return str(peer)[:64]

    trusted_nets = settings.trusted_proxy_networks
    if not trusted_nets or not _is_trusted_proxy(peer, trusted_nets):
        return str(peer)[:64]

    forwarded = request.headers.get("x-forwarded-for", "")
    if not forwarded.strip():
        return str(peer)[:64]

    candidate: ipaddress.IPv4Address | ipaddress.IPv6Address = peer
    for part in reversed(forwarded.split(",")):
        hop = _parse_ip(part)
        if hop is None:
            return str(candidate)[:64]
        if _is_trusted_proxy(hop, trusted_nets):
            candidate = hop
            continue
        return str(hop)[:64]
    return str(candidate)[:64]


def enforce_public_demo_mutation_rate_limit(request: Request, user: User) -> None:
    """Rate-limit mutating requests from ephemeral public demo sessions per workspace and client."""
    if not user.is_public_demo or not user.workspace_id:
        return
    window = settings.public_demo_mutation_window_seconds
    ws_id = str(user.workspace_id)
    client_key = f"{ws_id}:{client_rate_limit_key(request)}"
    client_retry = public_demo_rate_limiter.consume_many(
        (
            ("mutation_client", client_key, settings.public_demo_mutation_rate_limit, window),
            (
                "mutation_ws",
                ws_id,
                settings.public_demo_workspace_mutation_rate_limit,
                window,
            ),
        )
    )
    if client_retry is not None:
        raise RateLimitedError(
            "Public demo mutation rate limit exceeded; please slow down",
            retry_after=client_retry,
        )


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


async def _delete_workspaces_bottom_up(session: AsyncSession, workspace_ids: list[UUID]) -> int:
    """Delete targeted public demo workspaces bottom-up without affecting private rows."""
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
    return await _delete_workspaces_bottom_up(session, workspace_ids)


async def count_public_demo_records(session: AsyncSession) -> dict[str, int]:
    """Count remaining public demo workspace records across isolated tenant tables."""
    workspaces = (await session.scalar(select(func.count()).select_from(DemoWorkspace))) or 0
    users = (
        await session.scalar(
            select(func.count())
            .select_from(User)
            .where((User.is_public_demo.is_(True)) | (User.workspace_id.is_not(None)))
        )
    ) or 0
    crews = (
        await session.scalar(
            select(func.count()).select_from(Crew).where(Crew.workspace_id.is_not(None))
        )
    ) or 0
    facilities = (
        await session.scalar(
            select(func.count()).select_from(Facility).where(Facility.workspace_id.is_not(None))
        )
    ) or 0
    incidents = (
        await session.scalar(
            select(func.count()).select_from(Incident).where(Incident.workspace_id.is_not(None))
        )
    ) or 0
    return {
        "workspaces": int(workspaces),
        "users": int(users),
        "crews": int(crews),
        "facilities": int(facilities),
        "incidents": int(incidents),
        "total": int(workspaces + users + crews + facilities + incidents),
    }


async def purge_all_public_demo_workspaces(session: AsyncSession) -> int:
    """Purge all active and expired public demo workspaces before schema downgrade or rollback."""
    purged = 0
    while True:
        workspace_ids = list(
            await session.scalars(
                select(DemoWorkspace.id)
                .order_by(DemoWorkspace.expires_at)
                .limit(50)
                .with_for_update()
            )
        )
        if not workspace_ids:
            break
        purged += await _delete_workspaces_bottom_up(session, workspace_ids)
    return purged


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

        if data.workspace_code is None:
            # Serialize concurrent workspace creations in PostgreSQL so max-active cap holds strictly.
            await self.session.execute(
                select(
                    func.pg_advisory_xact_lock(
                        _WORKSPACE_CREATE_LOCK_CLASS, _WORKSPACE_CREATE_LOCK_ID
                    )
                )
            )
            server_time = await get_server_time_utc(self.session)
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
            server_time = await get_server_time_utc(self.session)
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
