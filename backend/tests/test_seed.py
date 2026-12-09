"""Real PostgreSQL tests for synthetic demo seeding and hosted credential hardening."""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.cli.seed import DEFAULT_LOCAL_DEMO_PASSWORD, _parse_args, seed_demo_data
from app.core.auth import hash_password, verify_password
from app.core.config import Settings
from app.models.facility import Facility, ResourceCapacity
from app.models.user import Crew, CrewMember, User, UserRole
from app.schemas.auth import LoginRequest
from app.services.auth import AuthService


def test_settings_parse_demo_user_passwords_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "DEMO_USER_PASSWORDS",
        '{"admin": "AdminHostPass#2026", "crew1": "CrewHostPass#2026"}',
    )
    monkeypatch.setenv("DEMO_USER_PASSWORD", "SharedHostPass#2026")
    monkeypatch.setenv("DEMO_USER_ROTATE_PASSWORDS", "true")
    cfg = Settings(_env_file=None)
    assert cfg.demo_user_password == "SharedHostPass#2026"
    assert cfg.demo_user_rotate_passwords is True
    assert cfg.demo_user_passwords == {
        "admin": "AdminHostPass#2026",
        "crew1": "CrewHostPass#2026",
    }

    monkeypatch.setenv("DEMO_USER_PASSWORDS", "not-json")
    with pytest.raises(ValueError, match="DEMO_USER_PASSWORDS"):
        _ = Settings(_env_file=None).demo_user_passwords


def test_seed_cli_parses_rotate_flag() -> None:
    assert _parse_args([]).rotate_passwords is False
    assert _parse_args(["--rotate-passwords"]).rotate_passwords is True


class TestSeedCredentials:
    @pytest.mark.parametrize("env_name", ["demo", "test"])
    async def test_local_and_ci_preserve_deterministic_credentials(
        self, db_session: AsyncSession, env_name: str
    ) -> None:
        first = await seed_demo_data(db_session, app_env=env_name, demo_mode=True)
        assert first == {
            "created_users": 12,
            "upgraded_default_users": 0,
            "rotated_users": 0,
            "preserved_existing_users": 0,
            "unchanged_users": 0,
        }

        crew1 = (await db_session.scalars(select(User).where(User.login == "crew1"))).one()
        admin = (await db_session.scalars(select(User).where(User.login == "admin"))).one()
        hospital1 = (await db_session.scalars(select(User).where(User.login == "hospital1"))).one()
        assert verify_password(DEFAULT_LOCAL_DEMO_PASSWORD, crew1.password_hash)
        assert verify_password(DEFAULT_LOCAL_DEMO_PASSWORD, admin.password_hash)
        assert verify_password(DEFAULT_LOCAL_DEMO_PASSWORD, hospital1.password_hash)

        second = await seed_demo_data(db_session, app_env=env_name, demo_mode=True)
        assert second["created_users"] == 0
        assert second["unchanged_users"] == 12

    @pytest.mark.parametrize(
        ("kwargs", "error_pattern"),
        [
            ({"app_env": "staging"}, "requires private credentials"),
            (
                {"app_env": "staging", "demo_user_password": "demo123"},
                "rejects the fixed local demo password",
            ),
            (
                {"app_env": "production", "demo_user_password": "too-short"},
                "requires at least 12 characters",
            ),
            (
                {
                    "app_env": "staging",
                    "demo_user_password": "ValidHostedPass!2026",
                    "demo_user_passwords": {"unknown_user": "AnotherHostedPass!2026"},
                },
                "unknown demo logins",
            ),
        ],
    )
    async def test_hosted_rejects_missing_default_or_weak_credentials(
        self, db_session: AsyncSession, kwargs: dict, error_pattern: str
    ) -> None:
        with pytest.raises(ValueError, match=error_pattern):
            await seed_demo_data(db_session, demo_mode=True, **kwargs)

    async def test_hosted_initializes_private_and_per_login_credentials_and_preserves_state(
        self, db_session: AsyncSession
    ) -> None:
        shared_pw = "HostedSharedSecret#2026"
        admin_pw = "HostedAdminSecret#2026"
        first = await seed_demo_data(
            db_session,
            app_env="staging",
            demo_mode=True,
            demo_user_password=shared_pw,
            demo_user_passwords={"admin": admin_pw},
        )
        assert first["created_users"] == 12

        crew_login = await AuthService(db_session).login(
            LoginRequest(login="crew1", password=shared_pw)
        )
        assert crew_login.user.login == "crew1"
        admin_login = await AuthService(db_session).login(
            LoginRequest(login="admin", password=admin_pw)
        )
        assert admin_login.user.login == "admin"

        crew1 = (await db_session.scalars(select(User).where(User.login == "crew1"))).one()
        assert not verify_password(DEFAULT_LOCAL_DEMO_PASSWORD, crew1.password_hash)

        # Modify a resource count, then re-seed repeatedly to confirm preservation & idempotency.
        facility = (
            await db_session.scalars(select(Facility).where(Facility.fixture_key == "HOSP_001"))
        ).one()
        capacity = (
            await db_session.scalars(
                select(ResourceCapacity).where(ResourceCapacity.facility_id == facility.id).limit(1)
            )
        ).one()
        capacity.staffed_free_count = 7
        await db_session.flush()

        second = await seed_demo_data(
            db_session,
            app_env="staging",
            demo_mode=True,
            demo_user_password=shared_pw,
            demo_user_passwords={"admin": admin_pw},
        )
        assert second == {
            "created_users": 0,
            "upgraded_default_users": 0,
            "rotated_users": 0,
            "preserved_existing_users": 0,
            "unchanged_users": 12,
        }
        await db_session.refresh(capacity)
        assert capacity.staffed_free_count == 7

    async def test_hosted_upgrades_legacy_default_accounts_safely(
        self, db_session: AsyncSession
    ) -> None:
        # Simulate pre-existing accounts carrying the fixed local default hash.
        await seed_demo_data(db_session, app_env="demo", demo_mode=True)
        hosted_pw = "HostedMigrationSecret#2026"

        result = await seed_demo_data(
            db_session,
            app_env="staging",
            demo_mode=True,
            demo_user_password=hosted_pw,
        )
        assert result["upgraded_default_users"] == 12
        assert result["created_users"] == 0

        crew1 = (await db_session.scalars(select(User).where(User.login == "crew1"))).one()
        assert not verify_password(DEFAULT_LOCAL_DEMO_PASSWORD, crew1.password_hash)
        assert verify_password(hosted_pw, crew1.password_hash)

    async def test_existing_custom_passwords_preserved_unless_explicitly_rotated(
        self, db_session: AsyncSession
    ) -> None:
        initial_pw = "InitialHostedSecret#2026"
        custom_admin_pw = "OperatorRotatedAdmin#99"
        rotated_pw = "RotatedHostedSecret#2026"

        await seed_demo_data(
            db_session,
            app_env="staging",
            demo_mode=True,
            demo_user_password=initial_pw,
        )
        admin = (await db_session.scalars(select(User).where(User.login == "admin"))).one()
        admin.password_hash = hash_password(custom_admin_pw)
        await db_session.flush()

        # Without rotate_passwords=True, existing private accounts are preserved safely.
        preserved_run = await seed_demo_data(
            db_session,
            app_env="staging",
            demo_mode=True,
            demo_user_password=rotated_pw,
        )
        assert preserved_run["preserved_existing_users"] == 12
        assert preserved_run["rotated_users"] == 0
        await db_session.refresh(admin)
        assert verify_password(custom_admin_pw, admin.password_hash)

        # With explicit rotate_passwords=True, configured accounts rotate cleanly.
        rotated_run = await seed_demo_data(
            db_session,
            app_env="staging",
            demo_mode=True,
            demo_user_password=rotated_pw,
            rotate_passwords=True,
        )
        assert rotated_run["rotated_users"] == 12
        await db_session.refresh(admin)
        assert verify_password(rotated_pw, admin.password_hash)

    async def test_conflicting_existing_role_rolls_back_atomically(
        self, db_session: AsyncSession
    ) -> None:
        db_session.add(
            User(
                login="dispatch1",
                role=UserRole.ADMIN,
                password_hash=hash_password("ExistingAdminPass#2026"),
                active=True,
            )
        )
        await db_session.flush()

        with pytest.raises(ValueError, match="conflicting assignment"):
            async with db_session.begin_nested():
                await seed_demo_data(
                    db_session,
                    app_env="staging",
                    demo_mode=True,
                    demo_user_password="HostedPassWord#2026",
                )

        # Savepoint rolled back cleanly: partial users like crew1 were not persisted.
        crew1 = await db_session.scalar(select(User).where(User.login == "crew1"))
        assert crew1 is None

    async def test_conflicting_existing_crew_fails_safely(self, db_session: AsyncSession) -> None:
        other_crew = Crew(demo_label="Ambulance 999")
        crew1_user = User(
            login="crew1",
            role=UserRole.CREW,
            password_hash=hash_password("ExistingCrewPass#2026"),
            active=True,
        )
        db_session.add_all([other_crew, crew1_user])
        await db_session.flush()
        db_session.add(CrewMember(crew_id=other_crew.id, user_id=crew1_user.id))
        await db_session.flush()

        with pytest.raises(ValueError, match="conflicting crew assignment"):
            async with db_session.begin_nested():
                await seed_demo_data(
                    db_session,
                    app_env="staging",
                    demo_mode=True,
                    demo_user_password="HostedPassWord#2026",
                )

        await db_session.refresh(crew1_user)
        assert verify_password("ExistingCrewPass#2026", crew1_user.password_hash)
