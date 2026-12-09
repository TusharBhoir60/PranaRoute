"""Snapshot and recovery tests - T11.

The client must be able to recover authoritative state after disconnect
by fetching a snapshot with the current event sequence watermark.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from starlette.websockets import WebSocketDisconnect

from app.api.v1 import events
from app.core.auth import hash_password
from app.core.config import settings
from app.main import create_app
from app.models.coordination import Hold, HoldState, Request, RequestKind, RequestState
from app.models.events import IncidentEvent
from app.models.facility import Facility, OperationalStatus, ResourceCapacity
from app.models.incident import ClinicalPayload, Incident, IncidentState
from app.models.user import Crew, CrewMember, User, UserRole


async def _setup_snapshot(test_engine: AsyncEngine) -> dict:
    """Create an incident with events for snapshot testing."""
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        facility = Facility(
            fixture_key=f"HOSP_SNAP_{uuid4().hex[:6]}",
            display_name="Snapshot Hospital",
            lat="19.0760",
            lon="72.8777",
            simulated=True,
        )
        session.add(facility)
        await session.flush()

        session.add(
            ResourceCapacity(
                facility_id=facility.id,
                resource_type="CATH_LAB_SLOT",
                staffed_free_count=2,
                operational_status=OperationalStatus.OPEN,
                observed_at=datetime.now(timezone.utc),
                version=1,
            )
        )

        crew = Crew(demo_label=f"Ambulance {uuid4().hex[:6]}")
        session.add(crew)
        await session.flush()

        incident = Incident(
            crew_id=crew.id,
            state=IncidentState.EN_ROUTE,
            location_ref="Synthetic Location, Mumbai",
            state_version=4,
            last_event_sequence=4,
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

        # Add some events
        for i, event_type in enumerate(
            ["incident.created", "intake.confirmed", "incident.en_route", "ranking.updated"]
        ):
            session.add(
                IncidentEvent(
                    incident_id=incident.id,
                    sequence=i + 1,
                    event_type=event_type,
                    state_version=i + 1,
                    payload={"test": f"data-{i}"},
                )
            )

        login = f"crew_snap_{uuid4().hex[:6]}"
        user = User(
            login=login,
            password_hash=hash_password("demo123"),
            role=UserRole.CREW,
            active=True,
        )
        session.add(user)
        await session.flush()
        session.add(CrewMember(crew_id=crew.id, user_id=user.id, active=True))

        await session.commit()

        return {
            "incident_id": incident.id,
            "facility_id": facility.id,
            "user_id": user.id,
            "login": login,
        }


async def _login(client, login: str) -> str:
    """Log in and return the access token."""
    response = await client.post("/api/v1/auth/login", json={"login": login, "password": "demo123"})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest.mark.asyncio
async def test_snapshot_returns_authoritative_state(client, test_engine):
    """Snapshot returns incident, events, and next sequence for recovery."""
    setup = await _setup_snapshot(test_engine)

    token = await _login(client, setup["login"])
    response = await client.get(
        f"/api/v1/incidents/{setup['incident_id']}/snapshot",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200, response.text
    data = response.json()

    # Verify structure
    assert "incident" in data
    assert "events" in data
    assert "next_sequence" in data
    assert "snapshot_at" in data

    # Verify incident data
    incident = data["incident"]
    assert incident["id"] == str(setup["incident_id"])
    assert incident["state"] == "EN_ROUTE"

    # Verify events
    events = data["events"]
    assert len(events) == 4
    assert events[0]["event_type"] == "incident.created"
    assert events[0]["payload"] == {}
    assert events[1]["event_type"] == "intake.confirmed"
    assert events[2]["event_type"] == "incident.en_route"
    assert events[3]["event_type"] == "ranking.updated"

    # Verify sequence numbers
    assert events[0]["sequence"] == 1
    assert events[3]["sequence"] == 4

    # Next sequence should be 5 (one past the last event)
    assert data["next_sequence"] == 5

    # Snapshot timestamp should be recent
    snapshot_at = datetime.fromisoformat(data["snapshot_at"].replace("Z", "+00:00"))
    assert snapshot_at > datetime.now(timezone.utc) - timedelta(seconds=10)


@pytest.mark.asyncio
async def test_snapshot_requires_authorization(client, test_engine):
    """Snapshot endpoint enforces object-level authorization."""
    setup = await _setup_snapshot(test_engine)

    # Create another crew user who shouldn't have access
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        other_crew = Crew(demo_label=f"Other Ambulance {uuid4().hex[:6]}")
        session.add(other_crew)
        await session.flush()

        other_login = f"other_crew_{uuid4().hex[:6]}"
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

    token = await _login(client, other_login)
    response = await client.get(
        f"/api/v1/incidents/{setup['incident_id']}/snapshot",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403, response.text


@pytest.mark.asyncio
async def test_snapshot_after_new_event(client, test_engine):
    """Snapshot reflects new events after they are added."""
    setup = await _setup_snapshot(test_engine)

    token = await _login(client, setup["login"])

    # Get initial snapshot
    response1 = await client.get(
        f"/api/v1/incidents/{setup['incident_id']}/snapshot",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response1.status_code == 200
    data1 = response1.json()
    initial_next_seq = data1["next_sequence"]

    mutation = await client.post(
        f"/api/v1/incidents/{setup['incident_id']}/destination",
        json={
            "facility_id": str(setup["facility_id"]),
            "expected_state_version": data1["incident"]["state_version"],
            "expected_destination_revision": data1["incident"]["destination_revision"],
        },
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": f"dest-{uuid4()}",
            "X-CSRF-Token": client.cookies["pranaroute_csrf"],
        },
    )
    assert mutation.status_code == 200

    response = await client.get(
        f"/api/v1/incidents/{setup['incident_id']}/snapshot",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    snapshot = response.json()
    assert snapshot["next_sequence"] == initial_next_seq + 1
    assert snapshot["events"][-1]["sequence"] == initial_next_seq
    assert snapshot["events"][-1]["event_type"] == "destination.changed"
    assert snapshot["incident"]["destination_facility_id"] == str(setup["facility_id"])
    assert snapshot["active_hold"] is None

    timeline = await client.get(
        f"/api/v1/incidents/{setup['incident_id']}/events",
        params={"after": initial_next_seq - 1},
    )
    assert timeline.status_code == 200
    assert timeline.json()["events"] == snapshot["events"][-1:]
    assert timeline.json()["next_sequence"] == initial_next_seq


@pytest.mark.asyncio
async def test_snapshot_empty_incident(client, test_engine):
    """Snapshot works for incident with no events yet."""
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        facility = Facility(
            fixture_key=f"HOSP_EMPTY_{uuid4().hex[:6]}",
            display_name="Empty Hospital",
            lat="19.0760",
            lon="72.8777",
            simulated=True,
        )
        session.add(facility)
        await session.flush()

        crew = Crew(demo_label=f"Ambulance {uuid4().hex[:6]}")
        session.add(crew)
        await session.flush()

        incident = Incident(
            crew_id=crew.id,
            state=IncidentState.CREATED,
            location_ref="Synthetic Location",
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

        login = f"empty_crew_{uuid4().hex[:6]}"
        user = User(
            login=login,
            password_hash=hash_password("demo123"),
            role=UserRole.CREW,
            active=True,
        )
        session.add(user)
        await session.flush()
        session.add(CrewMember(crew_id=crew.id, user_id=user.id, active=True))

        await session.commit()

        return_data = {
            "incident_id": incident.id,
            "login": login,
        }

    token = await _login(client, return_data["login"])
    response = await client.get(
        f"/api/v1/incidents/{return_data['incident_id']}/snapshot",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200, response.text
    data = response.json()

    assert data["incident"]["id"] == str(return_data["incident_id"])
    assert data["events"] == []
    assert data["next_sequence"] == 1


async def test_cookie_session_and_csrf_enforce_origin(client, test_engine, monkeypatch):
    setup = await _setup_snapshot(test_engine)
    monkeypatch.setattr(settings, "app_env", "staging")
    origin = settings.allowed_origins[0]
    base = "https://test"
    session_login = await client.post(
        f"{base}/api/v1/auth/login",
        headers={"Origin": origin, "X-Session-Mode": "cookie"},
        json={"login": setup["login"], "password": "demo123"},
    )
    assert session_login.status_code == 200
    assert "access_token" not in session_login.json().keys()
    assert session_login.headers["cache-control"] == "no-store"
    cookies = {
        first.split("=")[0]: {item.lower() for item in attrs}
        for first, *attrs in (
            cookie.split("; ") for cookie in session_login.headers.get_list("set-cookie")
        )
    }
    assert {"httponly", "secure", "samesite=lax", "path=/"} <= cookies[settings.session_cookie_name]
    assert {"secure", "samesite=lax", "path=/"} <= cookies["pranaroute_csrf"]
    assert "httponly" not in cookies["pranaroute_csrf"]

    me_url = f"{base}/api/v1/auth/me"
    me = await client.get(me_url)
    assert me.status_code == 200
    assert me.json()["crew_label"].startswith("Ambulance ")

    url = f"{base}/api/v1/auth/logout"
    csrf = client.cookies["pranaroute_csrf"]
    assert (await client.post(url, headers={"Origin": origin})).status_code == 403
    assert (
        await client.post(
            url, headers={"Origin": "https://untrusted.example", "X-CSRF-Token": csrf}
        )
    ).status_code == 403
    assert (await client.get(me_url)).status_code == 200
    assert (
        await client.post(url, headers={"Origin": origin, "X-CSRF-Token": csrf})
    ).status_code == 200
    assert (await client.get(me_url)).status_code == 401


async def test_websocket_cookie_origin_and_live_membership(test_engine, monkeypatch):
    setup = await _setup_snapshot(test_engine)
    monkeypatch.setattr(events, "async_session_maker", async_sessionmaker(test_engine))
    origin = settings.allowed_origins[0]
    path = f"/api/v1/incidents/ws/{setup['incident_id']}"

    client = TestClient(create_app())
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect(path, headers={"Origin": origin}),
    ):
        pass

    login = client.post(
        "/api/v1/auth/login",
        json={"login": setup["login"], "password": "demo123"},
        headers={"X-Session-Mode": "cookie"},
    )
    assert login.status_code == 200
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect(path, headers={"Origin": "https://untrusted.example"}),
    ):
        pass

    with client.websocket_connect(path, headers={"Origin": origin}) as socket:
        assert socket.receive_json() == {
            "type": "connected",
            "incident_id": str(setup["incident_id"]),
        }
        socket.send_text("ping")
        assert socket.receive_json() == {"type": "pong"}
        async with async_sessionmaker(test_engine).begin() as db:
            await db.execute(
                update(CrewMember)
                .where(CrewMember.user_id == setup["user_id"])
                .values(active=False)
            )
        socket.send_text("ping")
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
        assert closed.value.code == 1008


async def test_snapshot_exposes_risk_and_excludes_expired_hold_before_sweep(client, test_engine):
    setup = await _setup_snapshot(test_engine)
    sessions = async_sessionmaker(test_engine, expire_on_commit=False)
    now = datetime.now(timezone.utc)
    async with sessions.begin() as db:
        incident = await db.get(Incident, setup["incident_id"])
        incident.destination_facility_id = setup["facility_id"]
        request = Request(
            incident_id=incident.id,
            facility_id=incident.destination_facility_id,
            destination_revision=incident.destination_revision,
            state=RequestState.ACCEPTED_HELD,
            kind=RequestKind.SELECTED,
            bundle={"CATH_LAB_SLOT": 1},
            expires_at=now + timedelta(minutes=1),
        )
        db.add(request)
        await db.flush()
        hold = Hold(
            incident_id=incident.id,
            facility_id=incident.destination_facility_id,
            request_id=request.id,
            state=HoldState.ACTIVE,
            expires_at=now + timedelta(minutes=20),
            risk_at_risk=True,
        )
        db.add(hold)

    await _login(client, setup["login"])
    url = f"/api/v1/incidents/{setup['incident_id']}/snapshot"
    active = await client.get(url)
    assert active.status_code == 200
    assert active.json()["active_hold"]["id"] == str(hold.id)
    assert active.json()["active_hold"]["at_risk"] is True

    async with sessions.begin() as db:
        await db.execute(
            update(Hold).where(Hold.id == hold.id).values(expires_at=now - timedelta(seconds=1))
        )
    expired = await client.get(url)
    assert expired.status_code == 200
    assert expired.json()["active_hold"] is None
    async with sessions() as db:
        persisted_hold = await db.get(Hold, hold.id)
        assert persisted_hold.state == HoldState.ACTIVE
