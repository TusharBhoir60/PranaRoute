"""Pytest configuration and fixtures for PranaRoute backend tests.

Tests run against a real PostgreSQL 16 database (never SQLite). The schema is
created by applying the real Alembic migration, so the tests exercise the
same DDL that production uses.
"""

import asyncio
import os
import uuid
from collections.abc import AsyncGenerator, Generator
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from app.core.auth import hash_password
from app.models.facility import (
    Capability,
    EquipmentStatus,
    Facility,
    OperationalStatus,
    ReadinessSource,
    ResourceCapacity,
    ServiceExistsStatus,
    StabilizationStatus,
    StaffedStatus,
)
from app.models.incident import ClinicalPayload, Incident, IncidentState
from app.models.user import Crew, CrewMember, User, UserRole

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Dedicated disposable test database on the docker-compose PostgreSQL 16 instance.
# CI overrides this through TEST_DATABASE_URL (GitHub Actions postgres service).
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://pranaroute:pranaroute@localhost:5433/pranaroute_test",
)
TEST_DATABASE_URL_SYNC = os.environ.get("TEST_DATABASE_URL_SYNC") or TEST_DATABASE_URL.replace(
    "+asyncpg", "+psycopg"
)


def _reset_and_migrate() -> None:
    """Drop the public schema and re-apply the real Alembic migration."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine as create_sync_engine

    async_url = make_url(TEST_DATABASE_URL)
    sync_url = make_url(TEST_DATABASE_URL_SYNC)
    if (
        os.environ.get("APP_ENV") != "test"
        or sync_url.host not in {"localhost", "127.0.0.1", "::1", "db", "postgres"}
        or not (sync_url.database or "").endswith("_test")
        or (async_url.host, async_url.port, async_url.database)
        != (sync_url.host, sync_url.port, sync_url.database)
    ):
        raise RuntimeError(
            "Pytest requires APP_ENV=test and matching disposable local PostgreSQL URLs"
        )

    sync_engine = create_sync_engine(TEST_DATABASE_URL_SYNC)
    with sync_engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    sync_engine.dispose()

    # Point the migration environment at the disposable test database.
    os.environ["ALEMBIC_DATABASE_URL"] = TEST_DATABASE_URL_SYNC

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", TEST_DATABASE_URL_SYNC)
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
async def test_engine() -> AsyncGenerator[AsyncEngine, None]:
    """Create test database engine and initialize schema via real migrations."""
    from sqlalchemy.pool import NullPool

    test_engine = create_async_engine(TEST_DATABASE_URL, echo=False, poolclass=NullPool)
    _reset_and_migrate()
    yield test_engine
    await test_engine.dispose()


@pytest.fixture
async def db_session(test_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Create a database session for testing with transaction rollback."""
    async with test_engine.connect() as conn:
        transaction = await conn.begin()
        try:
            async with AsyncSession(
                bind=conn,
                expire_on_commit=False,
                autoflush=False,
                join_transaction_mode="create_savepoint",
            ) as session:
                yield session
        finally:
            await transaction.rollback()


# --- Fixture helpers ---


@pytest.fixture
async def crew_user(db_session: AsyncSession) -> User:
    """Create a crew user."""
    user = User(
        login=f"crew_{uuid.uuid4().hex[:8]}",
        password_hash=hash_password("demo123"),
        role=UserRole.CREW,
        active=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def dispatch_user(db_session: AsyncSession) -> User:
    """Create a dispatch user."""
    user = User(
        login=f"dispatch_{uuid.uuid4().hex[:8]}",
        password_hash=hash_password("demo123"),
        role=UserRole.DISPATCH,
        active=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def hospital_user(db_session: AsyncSession, facility: Facility) -> User:
    """Create a hospital user."""
    user = User(
        login=f"hospital_{uuid.uuid4().hex[:8]}",
        password_hash=hash_password("demo123"),
        role=UserRole.HOSPITAL,
        facility_id=facility.id,
        active=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def admin_user(db_session: AsyncSession) -> User:
    """Create an admin user."""
    user = User(
        login=f"admin_{uuid.uuid4().hex[:8]}",
        password_hash=hash_password("demo123"),
        role=UserRole.ADMIN,
        active=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture
async def crew(db_session: AsyncSession) -> Crew:
    """Create a crew."""
    crew = Crew(demo_label=f"Ambulance {uuid.uuid4().hex[:4]}")
    db_session.add(crew)
    await db_session.flush()
    return crew


@pytest.fixture
async def crew_member(db_session: AsyncSession, crew: Crew, crew_user: User) -> CrewMember:
    """Link crew member."""
    member = CrewMember(crew_id=crew.id, user_id=crew_user.id, active=True)
    db_session.add(member)
    await db_session.flush()
    return member


@pytest.fixture
async def facility(db_session: AsyncSession) -> Facility:
    """Create a facility with cath lab capability."""
    facility = Facility(
        fixture_key=f"HOSP_{uuid.uuid4().hex[:4]}",
        display_name="Test Hospital",
        lat=Decimal("19.0760"),
        lon=Decimal("72.8777"),
        stabilization_status=StabilizationStatus.CAPABLE,
        simulated=True,
    )
    db_session.add(facility)
    await db_session.flush()

    # Add CATH_LAB capability
    cap = Capability(
        facility_id=facility.id,
        service_code="CATH_LAB",
        exists_status=ServiceExistsStatus.EXISTS,
        staffed_status=StaffedStatus.STAFFED,
        equipment_status=EquipmentStatus.AVAILABLE,
        operational_status=OperationalStatus.OPEN,
        observed_at=datetime.now(timezone.utc),
        source=ReadinessSource.STAFF_PULSE,
        version=1,
    )
    db_session.add(cap)

    # Add capacities
    capacities = [
        ResourceCapacity(
            facility_id=facility.id,
            resource_type="CATH_LAB_SLOT",
            staffed_free_count=2,
            operational_status=OperationalStatus.OPEN,
            observed_at=datetime.now(timezone.utc),
            version=1,
        ),
        ResourceCapacity(
            facility_id=facility.id,
            resource_type="MONITORED_BED",
            staffed_free_count=5,
            operational_status=OperationalStatus.OPEN,
            observed_at=datetime.now(timezone.utc),
            version=1,
        ),
        ResourceCapacity(
            facility_id=facility.id,
            resource_type="RECEIVING_BAY",
            staffed_free_count=3,
            operational_status=OperationalStatus.OPEN,
            observed_at=datetime.now(timezone.utc),
            version=1,
        ),
    ]
    db_session.add_all(capacities)
    await db_session.flush()

    # Refresh facility with relationships to avoid lazy loading issues
    await db_session.refresh(facility, attribute_names=["capabilities", "resource_capacities"])

    return facility


@pytest.fixture
async def facility_no_cath(db_session: AsyncSession) -> Facility:
    """Create a facility without cath lab."""
    facility = Facility(
        fixture_key=f"HOSP_{uuid.uuid4().hex[:4]}",
        display_name="General Hospital",
        lat=Decimal("19.1000"),
        lon=Decimal("72.8300"),
        stabilization_status=StabilizationStatus.NOT_CAPABLE,
        simulated=True,
    )
    db_session.add(facility)
    await db_session.flush()

    cap = Capability(
        facility_id=facility.id,
        service_code="CATH_LAB",
        exists_status=ServiceExistsStatus.NOT_EXISTS,
        staffed_status=StaffedStatus.NOT_STAFFED,
        equipment_status=EquipmentStatus.UNAVAILABLE,
        operational_status=OperationalStatus.CLOSED,
        observed_at=datetime.now(timezone.utc),
        source=ReadinessSource.STAFF_PULSE,
        version=1,
    )
    db_session.add(cap)
    await db_session.flush()

    # Refresh facility with capabilities to avoid lazy loading issues
    await db_session.refresh(facility, attribute_names=["capabilities"])

    return facility


@pytest.fixture
async def incident(db_session: AsyncSession, crew: Crew) -> Incident:
    """Create a test incident."""
    incident = Incident(
        crew_id=crew.id,
        state=IncidentState.CREATED,
        location_ref="Test Location, Mumbai",
        simulated=True,
    )
    db_session.add(incident)
    await db_session.flush()

    payload = ClinicalPayload(
        incident_id=incident.id,
        pathway_code="STEMI_SUSPECTED",
        acuity_code="RED",
        observed_at=datetime.now(timezone.utc),
    )
    db_session.add(payload)
    await db_session.flush()

    return incident


@pytest.fixture
async def incident_en_route(db_session: AsyncSession, crew: Crew) -> Incident:
    """Create an EN_ROUTE incident."""
    incident = Incident(
        crew_id=crew.id,
        state=IncidentState.EN_ROUTE,
        location_ref="Test Location, Mumbai",
        simulated=True,
    )
    db_session.add(incident)
    await db_session.flush()

    payload = ClinicalPayload(
        incident_id=incident.id,
        pathway_code="STEMI_SUSPECTED",
        acuity_code="RED",
        observed_at=datetime.now(timezone.utc),
    )
    db_session.add(payload)
    await db_session.flush()

    # Refresh incident with clinical_payload to avoid lazy loading issues
    await db_session.refresh(incident, attribute_names=["clinical_payload"])

    return incident


@pytest.fixture
async def client(test_engine: AsyncEngine) -> AsyncGenerator[AsyncClient, None]:
    """Create an HTTP test client bound to the test database."""
    from app.core.database import get_db
    from app.main import create_app

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with AsyncSession(test_engine, expire_on_commit=False) as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
