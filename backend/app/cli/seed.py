"""Initialize missing synthetic demo records without resetting existing state."""

import argparse
import asyncio
import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import hash_password, verify_password
from app.core.config import settings
from app.core.database import async_session_maker
from app.models.facility import Capability, Facility, ResourceCapacity
from app.models.user import Crew, CrewMember, User, UserRole

logger = logging.getLogger(__name__)

LOCAL_DEMO_ENVS = frozenset({"demo", "test"})
DEFAULT_LOCAL_DEMO_PASSWORD = "demo123"
MIN_HOSTED_PASSWORD_LENGTH = 12
SYNTHETIC_CREW_LABELS = ("Ambulance 101", "Ambulance 102")


@lru_cache(maxsize=1)
def load_synthetic_facilities() -> list[dict]:
    """Load and validate synthetic facilities fixture once."""
    fixture_path = Path(__file__).resolve().parents[3] / "data" / "hospitals.json"
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    facilities = fixture["facilities"]
    if not fixture.get("synthetic") or not all(row.get("simulated") for row in facilities):
        raise ValueError("The demo seed requires synthetic facilities")
    return facilities


async def ensure_workspace_facilities_and_crews(
    session: AsyncSession,
    facilities: list[dict] | None = None,
    *,
    workspace_id: UUID | None = None,
) -> tuple[dict[str, UUID], dict[str, Facility]]:
    """Seed synthetic crews, facilities, capabilities, and capacities scoped to workspace_id."""
    fixture_facilities = load_synthetic_facilities() if facilities is None else facilities
    scope_crews = (
        Crew.workspace_id.is_(None) if workspace_id is None else Crew.workspace_id == workspace_id
    )
    scope_facilities = (
        Facility.workspace_id.is_(None)
        if workspace_id is None
        else Facility.workspace_id == workspace_id
    )
    crew_conflict_where = (
        Crew.workspace_id.is_(None) if workspace_id is None else Crew.workspace_id.isnot(None)
    )
    crew_conflict_cols = (
        [Crew.demo_label] if workspace_id is None else [Crew.workspace_id, Crew.demo_label]
    )
    facility_conflict_where = (
        Facility.workspace_id.is_(None)
        if workspace_id is None
        else Facility.workspace_id.isnot(None)
    )
    facility_conflict_cols = (
        [Facility.fixture_key]
        if workspace_id is None
        else [Facility.workspace_id, Facility.fixture_key]
    )

    crews_by_label: dict[str, UUID] = {}
    for crew_label in SYNTHETIC_CREW_LABELS:
        await session.execute(
            insert(Crew)
            .values(demo_label=crew_label, workspace_id=workspace_id)
            .on_conflict_do_nothing(
                index_elements=crew_conflict_cols, index_where=crew_conflict_where
            )
        )
        crew_id = (
            await session.scalars(select(Crew.id).where(Crew.demo_label == crew_label, scope_crews))
        ).one()
        crews_by_label[crew_label] = crew_id

    facilities_by_key: dict[str, Facility] = {}
    for row in fixture_facilities:
        values = {
            key: row[key]
            for key in (
                "fixture_key",
                "display_name",
                "lat",
                "lon",
                "stabilization_status",
                "simulated",
            )
        }
        values["workspace_id"] = workspace_id
        await session.execute(
            insert(Facility)
            .values(**values)
            .on_conflict_do_nothing(
                index_elements=facility_conflict_cols, index_where=facility_conflict_where
            )
        )
        facility = (
            await session.scalars(
                select(Facility).where(Facility.fixture_key == row["fixture_key"], scope_facilities)
            )
        ).one()
        if not facility.simulated:
            raise ValueError(f"Fixture key {facility.fixture_key} belongs to a non-demo facility")
        facilities_by_key[facility.fixture_key] = facility

        # Seed missing observations only. Existing counts and source times belong to the readiness writer.
        for model, fixture_key, identity in (
            (Capability, "capabilities", Capability.service_code),
            (ResourceCapacity, "resource_capacities", ResourceCapacity.resource_type),
        ):
            records = [
                {
                    **record,
                    "facility_id": facility.id,
                    "observed_at": datetime.fromisoformat(
                        record["observed_at"].replace("Z", "+00:00")
                    ),
                }
                for record in row[fixture_key]
            ]
            if records:
                await session.execute(
                    insert(model)
                    .values(records)
                    .on_conflict_do_nothing(index_elements=[model.facility_id, identity])
                )

    return crews_by_label, facilities_by_key


def _resolve_seed_passwords(
    *,
    expected_logins: tuple[str, ...],
    app_env: str,
    base_password: str | None,
    overrides: dict[str, str],
) -> dict[str, str]:
    """Resolve and validate synthetic credentials without leaking secret values."""
    unknown_logins = sorted(set(overrides) - set(expected_logins))
    if unknown_logins:
        raise ValueError(
            f"DEMO_USER_PASSWORDS references unknown demo logins: {', '.join(unknown_logins)}"
        )

    hosted = app_env not in LOCAL_DEMO_ENVS
    resolved: dict[str, str] = {}
    for login in expected_logins:
        candidate = overrides[login] if login in overrides else base_password
        if candidate is None:
            if hosted:
                raise ValueError(
                    f"Hosted seeding (APP_ENV={app_env}) requires private credentials for "
                    f"{login} via DEMO_USER_PASSWORD or DEMO_USER_PASSWORDS"
                )
            resolved[login] = DEFAULT_LOCAL_DEMO_PASSWORD
            continue

        if not isinstance(candidate, str) or not candidate.strip():
            raise ValueError(f"Seed password for {login} cannot be blank")
        if hosted and candidate.strip().lower() == DEFAULT_LOCAL_DEMO_PASSWORD:
            raise ValueError(
                f"Hosted seeding (APP_ENV={app_env}) rejects the fixed local demo password for {login}"
            )
        if hosted and len(candidate) < MIN_HOSTED_PASSWORD_LENGTH:
            raise ValueError(
                f"Hosted seeding (APP_ENV={app_env}) requires at least "
                f"{MIN_HOSTED_PASSWORD_LENGTH} characters for {login}"
            )
        resolved[login] = candidate
    return resolved


@asynccontextmanager
async def _seed_session(external_session: AsyncSession | None):
    if external_session is not None:
        yield external_session
        return
    async with async_session_maker.begin() as session:
        yield session


async def seed_demo_data(
    session: AsyncSession | None = None,
    *,
    app_env: str | None = None,
    demo_mode: bool | None = None,
    demo_user_password: str | None = None,
    demo_user_passwords: dict[str, str] | None = None,
    rotate_passwords: bool | None = None,
) -> dict[str, int]:
    """Seed synthetic demo facilities, capabilities, capacities, and role accounts."""
    resolved_env = settings.app_env if app_env is None else app_env
    resolved_demo_mode = settings.demo_mode if demo_mode is None else demo_mode
    if not resolved_demo_mode:
        raise RuntimeError("Seeding requires DEMO_MODE=true")

    facilities = load_synthetic_facilities()

    expected_logins = (
        "crew1",
        "crew2",
        "dispatch1",
        "admin",
        *(f"hospital{number}" for number in range(1, len(facilities) + 1)),
    )
    passwords_by_login = _resolve_seed_passwords(
        expected_logins=expected_logins,
        app_env=resolved_env,
        base_password=(
            settings.demo_user_password if demo_user_password is None else demo_user_password
        ),
        overrides=(
            settings.demo_user_passwords if demo_user_passwords is None else demo_user_passwords
        ),
    )
    hosted = resolved_env not in LOCAL_DEMO_ENVS
    should_rotate = (
        settings.demo_user_rotate_passwords if rotate_passwords is None else rotate_passwords
    )
    hashes_by_password: dict[str, str] = {}

    def password_hash_for(password: str) -> str:
        if password not in hashes_by_password:
            hashes_by_password[password] = hash_password(password)
        return hashes_by_password[password]

    summary = {
        "created_users": 0,
        "upgraded_default_users": 0,
        "rotated_users": 0,
        "preserved_existing_users": 0,
        "unchanged_users": 0,
    }

    async with _seed_session(session) as active_session:

        async def seed_user(login: str, role: UserRole, facility_id=None) -> User:
            target_password = passwords_by_login[login]
            target_hash = password_hash_for(target_password)
            inserted = await active_session.execute(
                insert(User)
                .values(
                    login=login,
                    role=role,
                    facility_id=facility_id,
                    password_hash=target_hash,
                )
                .on_conflict_do_nothing(index_elements=[User.login])
            )
            user = (
                await active_session.scalars(
                    select(User).where(User.login == login).with_for_update()
                )
            ).one()
            if user.is_public_demo or user.workspace_id is not None:
                raise ValueError(f"Demo account {login} belongs to an ephemeral public workspace")
            if user.role != role or user.facility_id not in (None, facility_id):
                raise ValueError(f"Demo account {login} has a conflicting assignment")
            user.facility_id = facility_id

            if inserted.rowcount == 1:
                summary["created_users"] += 1
            elif verify_password(target_password, user.password_hash):
                summary["unchanged_users"] += 1
            elif hosted and verify_password(DEFAULT_LOCAL_DEMO_PASSWORD, user.password_hash):
                user.password_hash = target_hash
                summary["upgraded_default_users"] += 1
                logger.info("Replaced default local password hash for hosted account %s", login)
            elif should_rotate:
                user.password_hash = target_hash
                summary["rotated_users"] += 1
            else:
                summary["preserved_existing_users"] += 1
                logger.warning(
                    "Preserved existing credentials for %s; pass --rotate-passwords to update",
                    login,
                )
            return user

        crews_by_label, facilities_by_key = await ensure_workspace_facilities_and_crews(
            active_session, facilities, workspace_id=None
        )

        for number in (1, 2):
            crew_label = f"Ambulance {100 + number}"
            crew_id = crews_by_label[crew_label]
            user = await seed_user(f"crew{number}", UserRole.CREW)
            conflicting_crew = await active_session.scalar(
                select(CrewMember.crew_id).where(
                    CrewMember.user_id == user.id,
                    CrewMember.crew_id != crew_id,
                )
            )
            if conflicting_crew is not None:
                raise ValueError(f"Demo account {user.login} has a conflicting crew assignment")
            await active_session.execute(
                insert(CrewMember)
                .values(crew_id=crew_id, user_id=user.id)
                .on_conflict_do_nothing(index_elements=[CrewMember.crew_id, CrewMember.user_id])
            )

        await seed_user("dispatch1", UserRole.DISPATCH)
        await seed_user("admin", UserRole.ADMIN)

        for number, row in enumerate(facilities, 1):
            facility = facilities_by_key[row["fixture_key"]]
            await seed_user(f"hospital{number}", UserRole.HOSPITAL, facility.id)

        await active_session.flush()

    logger.info(
        "Demo seed complete (env=%s): created=%d upgraded_default=%d rotated=%d preserved=%d unchanged=%d",
        resolved_env,
        summary["created_users"],
        summary["upgraded_default_users"],
        summary["rotated_users"],
        summary["preserved_existing_users"],
        summary["unchanged_users"],
    )
    return summary


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Initialize or safely refresh synthetic PranaRoute demo records."
    )
    parser.add_argument(
        "--rotate-passwords",
        action="store_true",
        help="Update existing accounts whose non-default passwords differ from configured credentials.",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args = _parse_args()
    asyncio.run(seed_demo_data(rotate_passwords=args.rotate_passwords or None))
