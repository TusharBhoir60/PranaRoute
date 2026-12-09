"""Initialize missing synthetic demo records without resetting existing state."""

import asyncio
import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.auth import hash_password
from app.core.config import settings
from app.core.database import async_session_maker
from app.models.facility import Capability, Facility, ResourceCapacity
from app.models.user import Crew, CrewMember, User, UserRole


async def seed_demo_data() -> None:
    if not settings.demo_mode:
        raise RuntimeError("Seeding requires DEMO_MODE=true")

    fixture_path = Path(__file__).resolve().parents[3] / "data" / "hospitals.json"
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    facilities = fixture["facilities"]
    if not fixture.get("synthetic") or not all(row.get("simulated") for row in facilities):
        raise ValueError("The demo seed requires synthetic facilities")

    password_hash = hash_password("demo123")
    async with async_session_maker.begin() as session:

        async def seed_user(login, role, facility_id=None):
            await session.execute(
                insert(User)
                .values(
                    login=login, role=role, facility_id=facility_id, password_hash=password_hash
                )
                .on_conflict_do_nothing(index_elements=[User.login])
            )
            user = (
                await session.scalars(select(User).where(User.login == login).with_for_update())
            ).one()
            if user.role != role or user.facility_id not in (None, facility_id):
                raise ValueError(f"Demo account {login} has a conflicting assignment")
            user.facility_id = facility_id
            return user

        for number in (1, 2):
            crew_label = f"Ambulance {100 + number}"
            await session.execute(
                insert(Crew)
                .values(demo_label=crew_label)
                .on_conflict_do_nothing(index_elements=[Crew.demo_label])
            )
            crew_id = (
                await session.scalars(select(Crew.id).where(Crew.demo_label == crew_label))
            ).one()
            user = await seed_user(f"crew{number}", UserRole.CREW)
            await session.execute(
                insert(CrewMember)
                .values(crew_id=crew_id, user_id=user.id)
                .on_conflict_do_nothing(index_elements=[CrewMember.crew_id, CrewMember.user_id])
            )

        await seed_user("dispatch1", UserRole.DISPATCH)
        await seed_user("admin", UserRole.ADMIN)

        for number, row in enumerate(facilities, 1):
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
            await session.execute(
                insert(Facility)
                .values(**values)
                .on_conflict_do_nothing(index_elements=[Facility.fixture_key])
            )
            facility = (
                await session.scalars(
                    select(Facility).where(Facility.fixture_key == row["fixture_key"])
                )
            ).one()
            if not facility.simulated:
                raise ValueError(
                    f"Fixture key {facility.fixture_key} belongs to a non-demo facility"
                )

            await seed_user(f"hospital{number}", UserRole.HOSPITAL, facility.id)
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


if __name__ == "__main__":
    asyncio.run(seed_demo_data())
