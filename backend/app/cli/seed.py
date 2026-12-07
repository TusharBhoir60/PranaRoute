"""Seed demo data command."""

from datetime import datetime, timezone
from decimal import Decimal

import typer
from sqlalchemy import select

from app.core.auth import hash_password
from app.core.database import async_session_maker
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
from app.models.user import Crew, CrewMember, User, UserRole

app = typer.Typer()


async def seed_demo_data():
    """Seed demo data."""
    async with async_session_maker() as session:
        # Check if already seeded
        result = await session.execute(select(User).limit(1))
        if result.scalar_one_or_none():
            typer.echo("Demo data already exists, skipping seed")
            return

        typer.echo("Seeding demo data...")

        # Create demo users
        password_hash = hash_password("demo123")

        # Crew users
        crew_user1 = User(
            login="crew1",
            password_hash=password_hash,
            role=UserRole.CREW,
            active=True,
        )
        crew_user2 = User(
            login="crew2",
            password_hash=password_hash,
            role=UserRole.CREW,
            active=True,
        )

        # Dispatch user
        dispatch_user = User(
            login="dispatch1",
            password_hash=password_hash,
            role=UserRole.DISPATCH,
            active=True,
        )

        # Hospital users (one per facility)
        hospital_users = []

        # Admin user
        admin_user = User(
            login="admin",
            password_hash=password_hash,
            role=UserRole.ADMIN,
            active=True,
        )

        session.add_all([crew_user1, crew_user2, dispatch_user, admin_user])
        await session.flush()

        # Create crews
        crew1 = Crew(demo_label="Ambulance 101")
        crew2 = Crew(demo_label="Ambulance 102")
        session.add_all([crew1, crew2])
        await session.flush()

        # Link users to crews
        crew_member1 = CrewMember(crew_id=crew1.id, user_id=crew_user1.id, active=True)
        crew_member2 = CrewMember(crew_id=crew2.id, user_id=crew_user2.id, active=True)
        session.add_all([crew_member1, crew_member2])

        # Create 8 synthetic facilities (Mumbai area)
        facilities_data = [
            {
                "fixture_key": "HOSP_001",
                "display_name": "City Cardiac Center",
                "lat": Decimal("19.0760"),
                "lon": Decimal("72.8777"),
                "stabilization_status": StabilizationStatus.CAPABLE,
            },
            {
                "fixture_key": "HOSP_002",
                "display_name": "Metro Heart Institute",
                "lat": Decimal("19.1197"),
                "lon": Decimal("72.9056"),
                "stabilization_status": StabilizationStatus.CAPABLE,
            },
            {
                "fixture_key": "HOSP_003",
                "display_name": "Apollo Hospitals Navi Mumbai",
                "lat": Decimal("19.0330"),
                "lon": Decimal("73.0297"),
                "stabilization_status": StabilizationStatus.CAPABLE,
            },
            {
                "fixture_key": "HOSP_004",
                "display_name": "Fortis Hospital Mulund",
                "lat": Decimal("19.1667"),
                "lon": Decimal("72.9500"),
                "stabilization_status": StabilizationStatus.CAPABLE,
            },
            {
                "fixture_key": "HOSP_005",
                "display_name": "Kokilaben Hospital",
                "lat": Decimal("19.1075"),
                "lon": Decimal("72.8250"),
                "stabilization_status": StabilizationStatus.NOT_CAPABLE,
            },
            {
                "fixture_key": "HOSP_006",
                "display_name": "Nanavati Hospital",
                "lat": Decimal("19.1000"),
                "lon": Decimal("72.8300"),
                "stabilization_status": StabilizationStatus.CAPABLE,
            },
            {
                "fixture_key": "HOSP_007",
                "display_name": "Lilavati Hospital",
                "lat": Decimal("19.0500"),
                "lon": Decimal("72.8200"),
                "stabilization_status": StabilizationStatus.NOT_CAPABLE,
            },
            {
                "fixture_key": "HOSP_008",
                "display_name": "Hinduja Hospital",
                "lat": Decimal("19.0400"),
                "lon": Decimal("72.8400"),
                "stabilization_status": StabilizationStatus.CAPABLE,
            },
        ]

        facilities = []
        for i, fdata in enumerate(facilities_data):
            facility = Facility(
                fixture_key=fdata["fixture_key"],
                display_name=fdata["display_name"],
                lat=fdata["lat"],
                lon=fdata["lon"],
                stabilization_status=fdata["stabilization_status"],
                simulated=True,
            )
            facilities.append(facility)
            session.add(facility)

            # Create hospital user for this facility
            hosp_user = User(
                login=f"hospital{i+1}",
                password_hash=password_hash,
                role=UserRole.HOSPITAL,
                facility_id=facility.id,
                active=True,
            )
            hospital_users.append(hosp_user)
            session.add(hosp_user)

        await session.flush()

        # Add capabilities and capacities for each facility
        for facility in facilities:
            is_cath_capable = facility.stabilization_status == StabilizationStatus.CAPABLE

            # Capabilities
            capabilities = [
                Capability(
                    facility_id=facility.id,
                    service_code="CATH_LAB",
                    exists_status=ServiceExistsStatus.EXISTS
                    if is_cath_capable
                    else ServiceExistsStatus.NOT_EXISTS,
                    staffed_status=StaffedStatus.STAFFED
                    if is_cath_capable
                    else StaffedStatus.NOT_STAFFED,
                    equipment_status=EquipmentStatus.AVAILABLE
                    if is_cath_capable
                    else EquipmentStatus.UNAVAILABLE,
                    operational_status=OperationalStatus.OPEN
                    if is_cath_capable
                    else OperationalStatus.CLOSED,
                    observed_at=datetime.now(timezone.utc),
                    source=ReadinessSource.STAFF_PULSE,
                    version=1,
                ),
                Capability(
                    facility_id=facility.id,
                    service_code="STROKE_UNIT",
                    exists_status=ServiceExistsStatus.EXISTS,
                    staffed_status=StaffedStatus.STAFFED,
                    equipment_status=EquipmentStatus.AVAILABLE,
                    operational_status=OperationalStatus.OPEN,
                    observed_at=datetime.now(timezone.utc),
                    source=ReadinessSource.STAFF_PULSE,
                    version=1,
                ),
                Capability(
                    facility_id=facility.id,
                    service_code="CT_SCANNER",
                    exists_status=ServiceExistsStatus.EXISTS,
                    staffed_status=StaffedStatus.STAFFED,
                    equipment_status=EquipmentStatus.AVAILABLE,
                    operational_status=OperationalStatus.OPEN,
                    observed_at=datetime.now(timezone.utc),
                    source=ReadinessSource.STAFF_PULSE,
                    version=1,
                ),
            ]
            session.add_all(capabilities)

            # Resource capacities
            cath_lab_slots = 2 if is_cath_capable else 0
            capacities = [
                ResourceCapacity(
                    facility_id=facility.id,
                    resource_type="CATH_LAB_SLOT",
                    staffed_free_count=cath_lab_slots,
                    operational_status=OperationalStatus.OPEN
                    if cath_lab_slots > 0
                    else OperationalStatus.CLOSED,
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
                ResourceCapacity(
                    facility_id=facility.id,
                    resource_type="STROKE_BED",
                    staffed_free_count=3,
                    operational_status=OperationalStatus.OPEN,
                    observed_at=datetime.now(timezone.utc),
                    version=1,
                ),
            ]
            session.add_all(capacities)

        await session.commit()
        typer.echo("Demo data seeded successfully!")


@app.command()
def seed():
    """Seed demo data."""
    import asyncio

    asyncio.run(seed_demo_data())


if __name__ == "__main__":
    app()
