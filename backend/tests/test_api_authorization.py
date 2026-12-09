"""API level authorization tests - T12.

The API must check the role *and* the object on every read and write: a
hospital may only act on its own facility, a crew only on its own incidents.
These tests drive the real HTTP endpoints against the test database.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.auth import hash_password
from app.models.coordination import Request, RequestKind, RequestState
from app.models.facility import Facility, OperationalStatus, ResourceCapacity
from app.models.incident import ClinicalPayload, Incident, IncidentState, RankSnapshot
from app.models.user import Crew, CrewMember, User, UserRole


async def _setup(test_engine: AsyncEngine) -> dict:
    """Create two facilities, two hospital users and a pending request."""
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        facility_a = Facility(
            fixture_key=f"HOSP_A_{uuid4().hex[:6]}",
            display_name="Hospital A",
            lat="19.0760",
            lon="72.8777",
            simulated=True,
        )
        facility_b = Facility(
            fixture_key=f"HOSP_B_{uuid4().hex[:6]}",
            display_name="Hospital B",
            lat="19.1000",
            lon="72.8300",
            simulated=True,
        )
        session.add_all([facility_a, facility_b])
        await session.flush()

        for facility in (facility_a, facility_b):
            session.add_all(
                [
                    ResourceCapacity(
                        facility_id=facility.id,
                        resource_type=resource_type,
                        staffed_free_count=2,
                        operational_status=OperationalStatus.OPEN,
                        observed_at=datetime.now(timezone.utc),
                        version=1,
                    )
                    for resource_type in ("CATH_LAB_SLOT", "MONITORED_BED", "RECEIVING_BAY")
                ]
            )

        crew = Crew(demo_label=f"Ambulance {uuid4().hex[:6]}")
        session.add(crew)
        await session.flush()

        incident = Incident(
            crew_id=crew.id,
            state=IncidentState.EN_ROUTE,
            destination_facility_id=facility_a.id,
            location_ref="Synthetic Location, Mumbai",
            simulated=True,
        )
        session.add(incident)
        await session.flush()
        session.add(
            ClinicalPayload(
                incident_id=incident.id,
                pathway_code="STEMI_SUSPECTED",
                acuity_code="RED",
                observed_at=datetime.now(timezone.utc),
            )
        )

        snapshot = RankSnapshot(
            incident_id=incident.id,
            destination_revision=incident.destination_revision,
            input_version_refs={},
            ruleset_version="test",
            policy_version="test",
            ranked=[{"facility_id": str(facility_a.id), "travel_minutes": 25}],
            excluded=[],
        )
        session.add(snapshot)
        await session.flush()
        request = Request(
            incident_id=incident.id,
            facility_id=facility_a.id,
            destination_revision=incident.destination_revision,
            state=RequestState.PENDING,
            kind=RequestKind.SELECTED,
            bundle={"CATH_LAB_SLOT": 1, "MONITORED_BED": 1, "RECEIVING_BAY": 1},
            rank_snapshot_id=snapshot.id,
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=60),
            version=1,
        )
        session.add(request)

        login_a = f"hosp_a_{uuid4().hex[:6]}"
        login_b = f"hosp_b_{uuid4().hex[:6]}"
        session.add_all(
            [
                User(
                    login=login_a,
                    password_hash=hash_password("demo123"),
                    role=UserRole.HOSPITAL,
                    facility_id=facility_a.id,
                    active=True,
                ),
                User(
                    login=login_b,
                    password_hash=hash_password("demo123"),
                    role=UserRole.HOSPITAL,
                    facility_id=facility_b.id,
                    active=True,
                ),
            ]
        )

        other_crew = Crew(demo_label=f"Ambulance B {uuid4().hex[:6]}")
        session.add(other_crew)
        await session.flush()

        other_login = f"crew_b_{uuid4().hex[:6]}"
        other_user = User(
            login=other_login,
            password_hash=hash_password("demo123"),
            role=UserRole.CREW,
            active=True,
        )
        session.add(other_user)
        await session.flush()
        session.add(CrewMember(crew_id=other_crew.id, user_id=other_user.id, active=True))

        await session.commit()

        return {
            "facility_a": facility_a.id,
            "facility_b": facility_b.id,
            "request_id": request.id,
            "incident_id": incident.id,
            "login_a": login_a,
            "login_b": login_b,
            "other_crew_login": other_login,
            "crew_id": crew.id,
            "other_crew_id": other_crew.id,
            "user_b_id": other_user.id,
        }


async def _login(client, login: str) -> tuple[str, str]:
    """Log in and return the access token and CSRF token."""
    response = await client.post("/api/v1/auth/login", json={"login": login, "password": "demo123"})
    assert response.status_code == 200, response.text
    access_token = response.json()["access_token"]
    # Extract CSRF token from cookie
    csrf_token = response.cookies.get("pranaroute_csrf")
    return access_token, csrf_token


@pytest.mark.asyncio
async def test_hospital_cannot_accept_another_facility_request(client, test_engine):
    """Hospital B cannot accept a request that belongs to hospital A."""
    setup = await _setup(test_engine)

    token_b, csrf_b = await _login(client, setup["login_b"])
    response = await client.post(
        f"/api/v1/incidents/requests/{setup['request_id']}/accept",
        json={
            "expected_request_version": 1,
            "expected_destination_revision": 0,
        },
        headers={
            "Authorization": f"Bearer {token_b}",
            "Idempotency-Key": f"accept-{uuid4()}",
            "X-CSRF-Token": csrf_b,
        },
    )

    assert response.status_code == 403, response.text


@pytest.mark.asyncio
async def test_hospital_can_accept_own_request(client, test_engine):
    """Hospital A can accept the request for its own facility."""
    setup = await _setup(test_engine)

    token_a, csrf_a = await _login(client, setup["login_a"])
    response = await client.post(
        f"/api/v1/incidents/requests/{setup['request_id']}/accept",
        json={
            "expected_request_version": 1,
            "expected_destination_revision": 0,
        },
        headers={
            "Authorization": f"Bearer {token_a}",
            "Idempotency-Key": f"accept-{uuid4()}",
            "X-CSRF-Token": csrf_a,
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["hold_id"]


@pytest.mark.asyncio
async def test_crew_cannot_read_another_crew_incident(client, test_engine):
    """A crew member cannot read an incident of another crew."""
    setup = await _setup(test_engine)

    token, _ = await _login(client, setup["other_crew_login"])
    response = await client.get(
        f"/api/v1/incidents/{setup['incident_id']}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403, response.text


@pytest.mark.asyncio
async def test_hospital_cannot_read_another_facility_details(client, test_engine):
    """A hospital cannot read the details of another facility."""
    setup = await _setup(test_engine)

    token_b, _ = await _login(client, setup["login_b"])
    response = await client.get(
        f"/api/v1/hospitals/{setup['facility_a']}",
        headers={"Authorization": f"Bearer {token_b}"},
    )

    assert response.status_code == 403, response.text


@pytest.mark.asyncio
async def test_hospital_cannot_list_crews_but_crew_can(client, test_engine):
    """Only crew and dispatch can list synthetic crew assignments."""
    setup = await _setup(test_engine)

    hospital_token, _ = await _login(client, setup["login_a"])
    denied = await client.get(
        "/api/v1/incidents/crews",
        headers={"Authorization": f"Bearer {hospital_token}"},
    )
    assert denied.status_code == 403, denied.text

    crew_token, _ = await _login(client, setup["other_crew_login"])
    allowed = await client.get(
        "/api/v1/incidents/crews",
        headers={"Authorization": f"Bearer {crew_token}"},
    )
    assert allowed.status_code == 200, allowed.text
    assert [row["id"] for row in allowed.json()] == [str(setup["other_crew_id"])]
