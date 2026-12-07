"""Pytest configuration and fixtures for PranaRoute backend tests."""

import asyncio
import uuid
from datetime import datetime, timezone, timedelta
from typing import AsyncGenerator, Generator
from decimal import Decimal

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import engine, async_session_maker, init_db
from app.core.config import settings
from app.models.base import Base
from app.models.user import User, UserRole, Crew, CrewMember
from app.models.facility import (
    Facility, Capability, ResourceCapacity, ReadinessReport,
    StabilizationStatus, ServiceExistsStatus, StaffedStatus,
    EquipmentStatus, OperationalStatus, ReadinessSource, ReadinessDisposition,
)
from app.models.incident import Incident, IncidentState, ClinicalPayload
from app.models.coordination import Request, Hold, HoldAllocation, RequestState, HoldState
from app.models.events import IncidentEvent
from app.core.auth import hash_password


# Test database URL - uses real PostgreSQL
TEST_DATABASE_URL = "postgresql+asyncpg://pranaroute:changeme@localhost:5432/pranaroute_test"


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
async def test_engine() -> AsyncGenerator:
    """Create test database engine."""
    test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield test_engine
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()


@pytest.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create a database session for testing."""
    async with async_session_maker(bind=test_engine) as session:
        yield session
        await session.rollback()


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Create an HTTP test client."""
    from app.main import create_app
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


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

    return incident