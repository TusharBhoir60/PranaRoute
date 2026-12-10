"""PostgreSQL-backed tests for isolated public demo workspaces and authentication."""

import asyncio
import importlib.util
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine as create_sync_engine
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from starlette.requests import Request as StarletteRequest
from starlette.websockets import WebSocketDisconnect

from app.core.auth import hash_password
from app.core.config import Settings, settings
from app.core.database import get_db
from app.main import create_app
from app.models.coordination import Hold, HoldAllocation
from app.models.coordination import Request as HospitalRequest
from app.models.events import Audit, IdempotencyRecord, IncidentEvent, Outbox
from app.models.facility import Facility
from app.models.incident import ClinicalPayload, Incident, RankSnapshot
from app.models.user import Crew, CrewMember, DemoWorkspace, User, UserRole
from app.services.workspace import (
    cleanup_expired_demo_workspaces,
    client_rate_limit_key,
    count_public_demo_records,
    public_demo_rate_limiter,
    purge_all_public_demo_workspaces,
)


@pytest.fixture(autouse=True)
def _reset_demo_rate_limiter():
    """Keep sliding-window rate-limit buckets isolated per test."""
    public_demo_rate_limiter.reset()
    yield
    public_demo_rate_limiter.reset()


@asynccontextmanager
async def _isolated_client(test_engine: AsyncEngine, *, base_url: str = "http://test"):
    """Create an independent HTTP client with its own cookie jar."""

    async def override_get_db():
        async with AsyncSession(test_engine, expire_on_commit=False) as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url=base_url) as ac:
        yield ac


async def _cleanup_workspaces(test_engine: AsyncEngine, workspace_ids: list[str | UUID]) -> None:
    """Deactivate and purge committed test workspaces without affecting other suites."""
    if not workspace_ids:
        return
    uuids = [UUID(str(wid)) for wid in workspace_ids]
    sessions = async_sessionmaker(test_engine, expire_on_commit=False)
    async with sessions.begin() as db:
        await db.execute(
            update(DemoWorkspace).where(DemoWorkspace.id.in_(uuids)).values(active=False)
        )
        await cleanup_expired_demo_workspaces(db, limit=100)


async def _start_demo_bearer(
    client: AsyncClient,
    role: str,
    *,
    workspace_code: str | None = None,
    facility_fixture_key: str | None = None,
    crew_label: str | None = None,
) -> dict:
    """Create or join a public demo session using bearer responses for multi-actor tests."""
    payload: dict = {"role": role}
    if workspace_code is not None:
        payload["workspace_code"] = workspace_code
    if facility_fixture_key is not None:
        payload["facility_fixture_key"] = facility_fixture_key
    if crew_label is not None:
        payload["crew_label"] = crew_label
    resp = await client.post("/api/v1/auth/demo", json=payload)
    assert resp.status_code == 200, resp.text
    csrf = resp.cookies.get("pranaroute_csrf") or ""
    client.cookies.clear()
    data = resp.json()
    data["_headers"] = {
        "Authorization": f"Bearer {data['access_token']}",
        "X-CSRF-Token": csrf,
        "Cookie": f"pranaroute_csrf={csrf}",
    }
    return data


@pytest.mark.asyncio
async def test_demo_options_exposes_only_non_admin_synthetic_roles(client: AsyncClient):
    """Discovery endpoint advertises Crew, Dispatch, Hospital, never Admin."""
    resp = await client.get("/api/v1/auth/demo/options")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["enabled"] is True
    assert data["roles"] == ["CREW", "DISPATCH", "HOSPITAL"]
    assert "ADMIN" not in data["roles"]
    assert len(data["facilities"]) == 8
    assert data["facilities"][0]["fixture_key"] == "HOSP_001"
    assert data["crews"] == ["Ambulance 101", "Ambulance 102"]
    assert data["workspace_ttl_seconds"] == settings.public_demo_workspace_ttl_seconds


@pytest.mark.asyncio
async def test_public_demo_cookie_session_csrf_and_origin_enforcement(
    test_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
):
    """Public cookie sessions preserve HttpOnly, Secure in staging, SameSite=Lax, and CSRF."""
    monkeypatch.setattr(settings, "app_env", "staging")
    workspace_ids: list[str] = []
    try:
        async with _isolated_client(test_engine, base_url="https://test") as browser_client:
            origin = "http://localhost:5173"
            resp = await browser_client.post(
                "/api/v1/auth/demo",
                json={"role": "CREW", "crew_label": "Ambulance 101"},
                headers={"X-Session-Mode": "cookie", "Origin": origin},
            )
            assert resp.status_code == 200, resp.text
            body = resp.json()
            assert body.get("access_token") is None
            assert "access_token" not in body
            assert body["user"]["is_public_demo"] is True
            assert body["user"]["role"] == "CREW"
            assert body["user"]["workspace_id"]
            assert body["user"]["workspace_code"]
            assert body["user"]["workspace_expires_at"]
            workspace_ids.append(body["user"]["workspace_id"])

            set_cookies = resp.headers.get_list("set-cookie")
            session_cookie_hdr = next(c for c in set_cookies if c.startswith("pranaroute_session="))
            assert "httponly" in session_cookie_hdr.lower()
            assert "secure" in session_cookie_hdr.lower()
            assert "samesite=lax" in session_cookie_hdr.lower()

            csrf_cookie_hdr = next(c for c in set_cookies if c.startswith("pranaroute_csrf="))
            assert "HttpOnly" not in csrf_cookie_hdr
            assert "Secure" in csrf_cookie_hdr
            csrf_token = browser_client.cookies.get("pranaroute_csrf")
            assert csrf_token

            me = await browser_client.get("/api/v1/auth/me")
            assert me.status_code == 200, me.text
            assert me.json()["id"] == body["user"]["id"]
            assert me.json()["workspace_code"] == body["user"]["workspace_code"]

            crews = await browser_client.get("/api/v1/incidents/crews")
            assert crews.status_code == 200, crews.text
            crew_id = crews.json()[0]["id"]

            # Missing CSRF token fails on cookie mutation.
            no_csrf = await browser_client.post(
                "/api/v1/incidents",
                json={"crew_id": crew_id, "location_ref": "Andheri Station, Mumbai"},
                headers={"Origin": origin, "Idempotency-Key": f"nocsrf-{uuid4()}"},
            )
            assert no_csrf.status_code == 403

            # Untrusted Origin fails on cookie mutation.
            bad_origin = await browser_client.post(
                "/api/v1/incidents",
                json={"crew_id": crew_id, "location_ref": "Andheri Station, Mumbai"},
                headers={
                    "Origin": "https://attacker.example",
                    "X-CSRF-Token": csrf_token,
                    "Idempotency-Key": f"badorg-{uuid4()}",
                },
            )
            assert bad_origin.status_code == 403

            # Valid CSRF + trusted Origin creates incident cleanly.
            created = await browser_client.post(
                "/api/v1/incidents",
                json={"crew_id": crew_id, "location_ref": "Andheri Station, Mumbai"},
                headers={
                    "Origin": origin,
                    "X-CSRF-Token": csrf_token,
                    "Idempotency-Key": f"ok-{uuid4()}",
                },
            )
            assert created.status_code == 201, created.text

            # Cookie logout with CSRF clears session and disables ephemeral demo user.
            out = await browser_client.post(
                "/api/v1/auth/logout",
                headers={"Origin": origin, "X-CSRF-Token": csrf_token},
            )
            assert out.status_code == 200
            assert (await browser_client.get("/api/v1/auth/me")).status_code == 401
    finally:
        await _cleanup_workspaces(test_engine, workspace_ids)


@pytest.mark.asyncio
async def test_public_demo_never_allows_admin_password_login_or_simulation(
    client: AsyncClient, test_engine: AsyncEngine
):
    """Public demo users cannot hold ADMIN role, use password login, or read /simulation/*."""
    workspace_ids: list[str] = []
    try:
        # 1. API rejects ADMIN role in public demo entry.
        admin_req = await client.post("/api/v1/auth/demo", json={"role": "ADMIN"})
        assert admin_req.status_code == 422

        # 2. DB constraint blocks public demo user from carrying ADMIN role.
        sessions = async_sessionmaker(test_engine, expire_on_commit=False)
        crew_session = await _start_demo_bearer(client, "CREW")
        ws_id = UUID(crew_session["user"]["workspace_id"])
        workspace_ids.append(str(ws_id))

        async with sessions() as db:
            db.add(
                User(
                    login=f"bad_demo_admin_{uuid4().hex[:6]}",
                    password_hash="!",
                    role=UserRole.ADMIN,
                    workspace_id=ws_id,
                    is_public_demo=True,
                    active=True,
                )
            )
            with pytest.raises(IntegrityError):
                await db.commit()
            await db.rollback()

        # 3. Ephemeral demo account cannot log in via /auth/login password flow.
        login = crew_session["user"]["login"]
        for candidate_pw in ("!", "demo123", ""):
            pw_resp = await client.post(
                "/api/v1/auth/login",
                json={"login": login, "password": candidate_pw or "x"},
            )
            assert pw_resp.status_code == 401

        # 4. Non-admin public demo roles receive 403 on simulation endpoints.
        ws_code = crew_session["user"]["workspace_code"]
        dispatch_session = await _start_demo_bearer(client, "DISPATCH", workspace_code=ws_code)
        hospital_session = await _start_demo_bearer(
            client, "HOSPITAL", workspace_code=ws_code, facility_fixture_key="HOSP_001"
        )
        for role_session in (crew_session, dispatch_session, hospital_session):
            hdrs = {"Authorization": f"Bearer {role_session['access_token']}"}
            ev = await client.get("/api/v1/simulation/evidence", headers=hdrs)
            assert ev.status_code == 403
            rst = await client.post(
                "/api/v1/simulation/reset",
                json={"fixture_scenario": "default", "confirm": True},
                headers=hdrs,
            )
            assert rst.status_code == 403
    finally:
        await _cleanup_workspaces(test_engine, workspace_ids)


@pytest.mark.asyncio
async def test_private_login_still_works_and_isolates_from_public_workspaces(
    client: AsyncClient, test_engine: AsyncEngine
):
    """Existing staff/admin password auth keeps working and never leaks into public workspaces."""
    workspace_ids: list[str] = []
    private_ids: dict[str, UUID] = {}
    sessions = async_sessionmaker(test_engine, expire_on_commit=False)
    private_login = f"priv_crew_{uuid4().hex[:6]}"
    private_admin_login = f"priv_admin_{uuid4().hex[:6]}"

    try:
        async with sessions.begin() as db:
            crew = Crew(demo_label=f"Ambulance Priv {uuid4().hex[:4]}")
            db.add(crew)
            await db.flush()
            priv_user = User(
                login=private_login,
                password_hash=hash_password("PrivatePass#2026"),
                role=UserRole.CREW,
                active=True,
                is_public_demo=False,
                workspace_id=None,
            )
            priv_admin = User(
                login=private_admin_login,
                password_hash=hash_password("PrivateAdmin#2026"),
                role=UserRole.ADMIN,
                active=True,
                is_public_demo=False,
                workspace_id=None,
            )
            db.add_all([priv_user, priv_admin])
            await db.flush()
            db.add(CrewMember(crew_id=crew.id, user_id=priv_user.id, active=True))
            priv_inc = Incident(
                crew_id=crew.id,
                location_ref="Private Baseline Location",
                simulated=True,
                workspace_id=None,
            )
            db.add(priv_inc)
            await db.flush()
            private_ids = {
                "crew_id": crew.id,
                "user_id": priv_user.id,
                "admin_id": priv_admin.id,
                "incident_id": priv_inc.id,
            }

        # Private login works and carries workspace_id=None, is_public_demo=False.
        priv_resp = await client.post(
            "/api/v1/auth/login", json={"login": private_login, "password": "PrivatePass#2026"}
        )
        assert priv_resp.status_code == 200, priv_resp.text
        client.cookies.clear()
        priv_data = priv_resp.json()
        assert priv_data["user"]["is_public_demo"] is False
        assert priv_data["user"].get("workspace_id") is None
        priv_hdr = {"Authorization": f"Bearer {priv_data['access_token']}"}

        # Private admin can read simulation evidence.
        adm_resp = await client.post(
            "/api/v1/auth/login",
            json={"login": private_admin_login, "password": "PrivateAdmin#2026"},
        )
        assert adm_resp.status_code == 200
        client.cookies.clear()
        adm_ev = await client.get(
            "/api/v1/simulation/evidence",
            headers={"Authorization": f"Bearer {adm_resp.json()['access_token']}"},
        )
        assert adm_ev.status_code == 200

        # Create public workspace and verify bidirectional invisibility with private records.
        pub_crew = await _start_demo_bearer(client, "CREW")
        workspace_ids.append(pub_crew["user"]["workspace_id"])
        pub_dispatch = await _start_demo_bearer(
            client, "DISPATCH", workspace_code=pub_crew["user"]["workspace_code"]
        )
        pub_hdr = {"Authorization": f"Bearer {pub_dispatch['access_token']}"}

        pub_inc_resp = await client.post(
            "/api/v1/incidents",
            json={
                "crew_id": pub_crew["user"]["crew_id"],
                "location_ref": "Andheri Station, Mumbai",
            },
            headers={
                **pub_crew["_headers"],
                "Idempotency-Key": f"pubinc-{uuid4()}",
            },
        )
        assert pub_inc_resp.status_code == 201
        pub_inc_id = pub_inc_resp.json()["id"]

        # Public dispatcher only sees public workspace incidents, never private incident.
        pub_list = await client.get("/api/v1/incidents", headers=pub_hdr)
        assert pub_list.status_code == 200
        assert [row["id"] for row in pub_list.json()] == [pub_inc_id]
        assert (
            await client.get(f"/api/v1/incidents/{private_ids['incident_id']}", headers=pub_hdr)
        ).status_code == 403

        # Private crew only sees its private incident and is denied public incident.
        priv_list = await client.get("/api/v1/incidents", headers=priv_hdr)
        assert priv_list.status_code == 200
        assert str(private_ids["incident_id"]) in [row["id"] for row in priv_list.json()]
        assert pub_inc_id not in [row["id"] for row in priv_list.json()]
        assert (
            await client.get(f"/api/v1/incidents/{pub_inc_id}", headers=priv_hdr)
        ).status_code == 403
    finally:
        await _cleanup_workspaces(test_engine, workspace_ids)
        if private_ids:
            async with sessions.begin() as db:
                await db.execute(delete(Incident).where(Incident.id == private_ids["incident_id"]))
                await db.execute(
                    delete(CrewMember).where(CrewMember.crew_id == private_ids["crew_id"])
                )
                await db.execute(delete(Crew).where(Crew.id == private_ids["crew_id"]))
                await db.execute(
                    delete(User).where(
                        User.id.in_([private_ids["user_id"], private_ids["admin_id"]])
                    )
                )


@pytest.mark.asyncio
async def test_shared_workspace_coordination_and_cross_workspace_isolation(
    client: AsyncClient, test_engine: AsyncEngine
):
    """Shared demo code enables Crew/Hospital/Dispatch coordination while isolating Workspace B."""
    workspace_ids: list[str] = []
    try:
        # Workspace A: Crew creates, Hospital (HOSP_001) & Dispatch join with normalized code.
        crew_a = await _start_demo_bearer(client, "CREW", crew_label="Ambulance 101")
        ws_a = crew_a["user"]["workspace_id"]
        code_a = crew_a["user"]["workspace_code"]
        workspace_ids.append(ws_a)

        compact_code_a = code_a.replace("-", "").lower()
        hosp_a = await _start_demo_bearer(
            client, "HOSPITAL", workspace_code=compact_code_a, facility_fixture_key="HOSP_001"
        )
        disp_a = await _start_demo_bearer(client, "DISPATCH", workspace_code=code_a)
        assert hosp_a["user"]["workspace_id"] == ws_a
        assert disp_a["user"]["workspace_id"] == ws_a

        # Workspace B: Completely separate visitor session.
        crew_b = await _start_demo_bearer(client, "CREW", crew_label="Ambulance 101")
        ws_b = crew_b["user"]["workspace_id"]
        code_b = crew_b["user"]["workspace_code"]
        workspace_ids.append(ws_b)
        assert ws_b != ws_a
        assert code_b != code_a
        hosp_b = await _start_demo_bearer(
            client, "HOSPITAL", workspace_code=code_b, facility_fixture_key="HOSP_001"
        )
        disp_b = await _start_demo_bearer(client, "DISPATCH", workspace_code=code_b)

        crew_a_hdr = crew_a["_headers"]
        hosp_a_hdr = hosp_a["_headers"]
        disp_a_hdr = disp_a["_headers"]
        crew_b_hdr = crew_b["_headers"]
        hosp_b_hdr = hosp_b["_headers"]
        disp_b_hdr = disp_b["_headers"]

        # Read baseline capacity in Workspace B before Workspace A holds HOSP_001.
        b_hosp_before = await client.get(
            f"/api/v1/hospitals/{hosp_b['user']['facility_id']}", headers=hosp_b_hdr
        )
        assert b_hosp_before.status_code == 200
        b_cath_before = next(
            r["staffed_free_count"]
            for r in b_hosp_before.json()["resource_capacities"]
            if r["resource_type"] == "CATH_LAB_SLOT"
        )

        # Full workflow inside Workspace A: create -> intake -> rank -> destination -> en-route.
        inc_resp = await client.post(
            "/api/v1/incidents",
            json={"crew_id": crew_a["user"]["crew_id"], "location_ref": "Andheri Station, Mumbai"},
            headers={**crew_a_hdr, "Idempotency-Key": f"c-{uuid4()}"},
        )
        assert inc_resp.status_code == 201, inc_resp.text
        inc_a = inc_resp.json()
        inc_id = inc_a["id"]

        intake_resp = await client.post(
            f"/api/v1/incidents/{inc_id}/intake",
            json={
                "origin": "Andheri Station, Mumbai",
                "pathway_code": "STEMI_SUSPECTED",
                "acuity_code": "RED",
                "observed_at": inc_a["created_at"],
                "expected_state_version": inc_a["state_version"],
            },
            headers={**crew_a_hdr, "Idempotency-Key": f"i-{uuid4()}"},
        )
        assert intake_resp.status_code == 200, intake_resp.text
        inc_a = intake_resp.json()

        rank_resp = await client.post(
            f"/api/v1/incidents/{inc_id}/rank",
            json={
                "expected_state_version": inc_a["state_version"],
                "location_ref": "Andheri Station, Mumbai",
            },
            headers={**crew_a_hdr, "Idempotency-Key": f"r-{uuid4()}"},
        )
        assert rank_resp.status_code == 201, rank_resp.text
        rank_data = rank_resp.json()
        ranked_ids = {r["facility_id"] for r in rank_data["ranked"]}
        ws_a_hosp_id = hosp_a["user"]["facility_id"]
        assert ws_a_hosp_id in ranked_ids
        assert hosp_b["user"]["facility_id"] not in ranked_ids

        dest_resp = await client.post(
            f"/api/v1/incidents/{inc_id}/destination",
            json={
                "facility_id": ws_a_hosp_id,
                "expected_state_version": inc_a["state_version"],
                "expected_destination_revision": inc_a["destination_revision"],
            },
            headers={**crew_a_hdr, "Idempotency-Key": f"d-{uuid4()}"},
        )
        assert dest_resp.status_code == 200, dest_resp.text
        inc_a = dest_resp.json()

        enroute_resp = await client.post(
            f"/api/v1/incidents/{inc_id}/en-route",
            json={"expected_state_version": inc_a["state_version"]},
            headers={**crew_a_hdr, "Idempotency-Key": f"e-{uuid4()}"},
        )
        assert enroute_resp.status_code == 200, enroute_resp.text
        inc_a = enroute_resp.json()

        # Crew A submits hospital request -> Hospital A accepts.
        req_resp = await client.post(
            f"/api/v1/incidents/{inc_id}/requests",
            json={
                "facility_id": ws_a_hosp_id,
                "expected_state_version": inc_a["state_version"],
                "expected_destination_revision": inc_a["destination_revision"],
                "rank_snapshot_id": rank_data["rank_snapshot_id"],
            },
            headers={**crew_a_hdr, "Idempotency-Key": f"req-{uuid4()}"},
        )
        assert req_resp.status_code == 201, req_resp.text
        req_a = req_resp.json()

        # Cross-workspace attempts against Request A and Incident A must return 403.
        assert (
            await client.post(
                f"/api/v1/incidents/requests/{req_a['id']}/accept",
                json={
                    "expected_request_version": req_a["version"],
                    "expected_destination_revision": req_a["destination_revision"],
                },
                headers={**hosp_b_hdr, "Idempotency-Key": f"xacc-{uuid4()}"},
            )
        ).status_code == 403
        for cross_hdr in (crew_b_hdr, hosp_b_hdr, disp_b_hdr):
            assert (
                await client.get(f"/api/v1/incidents/{inc_id}", headers=cross_hdr)
            ).status_code == 403
            assert (
                await client.get(f"/api/v1/incidents/{inc_id}/snapshot", headers=cross_hdr)
            ).status_code == 403
            assert (
                await client.get(f"/api/v1/incidents/{inc_id}/events", headers=cross_hdr)
            ).status_code == 403
            assert (
                await client.get(f"/api/v1/hospitals/{ws_a_hosp_id}/requests", headers=cross_hdr)
            ).status_code == 403
        assert (await client.get("/api/v1/incidents", headers=disp_b_hdr)).json() == []
        assert (
            await client.post(
                f"/api/v1/hospitals/{ws_a_hosp_id}/readiness",
                json={
                    "resource_type": "CATH_LAB_SLOT",
                    "source_event_id": str(uuid4()),
                    "source_version": 99,
                    "expected_capacity_version": 1,
                    "observed_at": inc_a["created_at"],
                    "count": 0,
                    "operational_status": "CLOSED",
                },
                headers={**hosp_b_hdr, "Idempotency-Key": f"xrd-{uuid4()}"},
            )
        ).status_code == 403

        # Hospital A accepts Request A -> Hold created, Dispatch A & Hospital A see it.
        accept_resp = await client.post(
            f"/api/v1/incidents/requests/{req_a['id']}/accept",
            json={
                "expected_request_version": req_a["version"],
                "expected_destination_revision": req_a["destination_revision"],
            },
            headers={**hosp_a_hdr, "Idempotency-Key": f"acc-{uuid4()}"},
        )
        assert accept_resp.status_code == 200, accept_resp.text
        hold_id = accept_resp.json()["hold_id"]

        assert (
            await client.post(
                f"/api/v1/holds/{hold_id}/renew",
                json={"expected_hold_version": 1, "latest_eta_minutes": 15},
                headers={**disp_b_hdr, "Idempotency-Key": f"xren-{uuid4()}"},
            )
        ).status_code == 403

        # Workspace B HOSP_001 capacity was untouched by Workspace A hold.
        b_hosp_after = await client.get(
            f"/api/v1/hospitals/{hosp_b['user']['facility_id']}", headers=hosp_b_hdr
        )
        b_cath_after = next(
            r["staffed_free_count"]
            for r in b_hosp_after.json()["resource_capacities"]
            if r["resource_type"] == "CATH_LAB_SLOT"
        )
        assert b_cath_after == b_cath_before

        # Dispatch A sees Workspace A incident; Hospital A sees authorized pre-alert.
        assert [
            row["id"] for row in (await client.get("/api/v1/incidents", headers=disp_a_hdr)).json()
        ] == [inc_id]
        assert (
            await client.get(f"/api/v1/incidents/{inc_id}/pre-alert", headers=hosp_a_hdr)
        ).status_code == 200
        assert (
            await client.get(f"/api/v1/incidents/{inc_id}/pre-alert", headers=hosp_b_hdr)
        ).status_code == 403

        # WebSocket subscription honors workspace boundaries via HttpOnly session cookie.
        ws_client = TestClient(create_app())
        ws_path = f"/api/v1/incidents/ws/{inc_id}"
        ws_client.cookies.set(settings.session_cookie_name, disp_b["access_token"])
        with (
            pytest.raises(WebSocketDisconnect) as cross_ws_closed,
            ws_client.websocket_connect(ws_path, headers={"Origin": "http://localhost:5173"}),
        ):
            pass
        assert cross_ws_closed.value.code == 1008

        ws_client.cookies.set(settings.session_cookie_name, disp_a["access_token"])
        with ws_client.websocket_connect(
            ws_path, headers={"Origin": "http://localhost:5173"}
        ) as sock:
            assert sock.receive_json() == {"type": "connected", "incident_id": inc_id}
            sock.send_text("ping")
            assert sock.receive_json() == {"type": "pong"}

        # Complete vitals -> arrive -> handover in Workspace A.
        snap = (await client.get(f"/api/v1/incidents/{inc_id}/snapshot", headers=crew_a_hdr)).json()
        ver = snap["incident"]["state_version"]
        vitals = await client.post(
            f"/api/v1/incidents/{inc_id}/vitals",
            json={
                "sample_id": str(uuid4()),
                "observation_time": inc_a["created_at"],
                "vitals": {"heart_rate": 84, "spo2": 96},
                "expected_state_version": ver,
            },
            headers={**crew_a_hdr, "Idempotency-Key": f"vit-{uuid4()}"},
        )
        assert vitals.status_code == 200, vitals.text
        ver = vitals.json()["state_version"]

        arrive = await client.post(
            f"/api/v1/incidents/{inc_id}/arrive",
            json={
                "expected_state_version": ver,
                "expected_destination_revision": snap["incident"]["destination_revision"],
            },
            headers={**crew_a_hdr, "Idempotency-Key": f"arr-{uuid4()}"},
        )
        assert arrive.status_code == 200, arrive.text
        ver = arrive.json()["state_version"]

        handover = await client.post(
            f"/api/v1/incidents/{inc_id}/handover",
            json={"expected_state_version": ver, "acknowledgement": True},
            headers={**hosp_a_hdr, "Idempotency-Key": f"ho-{uuid4()}"},
        )
        assert handover.status_code == 200, handover.text
        assert handover.json()["state"] == "HANDED_OVER"
    finally:
        await _cleanup_workspaces(test_engine, workspace_ids)


@pytest.mark.asyncio
async def test_logout_expiry_rate_limits_cap_and_cleanup(
    client: AsyncClient, test_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
):
    """Covers invalid codes, selective logout, workspace expiry, rate limits, cap, and cleanup."""
    workspace_ids: list[str] = []
    sessions = async_sessionmaker(test_engine, expire_on_commit=False)

    try:
        # Invalid or malformed join codes return uniform 401.
        for bad_code in ("INVALID-CODE-9999", "0000-1111-OOOO"):
            bad = await client.post(
                "/api/v1/auth/demo", json={"role": "DISPATCH", "workspace_code": bad_code}
            )
            assert bad.status_code == 401

        # Logout revokes only the signing-out participant, leaving peer active.
        crew_a = await _start_demo_bearer(client, "CREW")
        ws_id = crew_a["user"]["workspace_id"]
        ws_code = crew_a["user"]["workspace_code"]
        workspace_ids.append(ws_id)
        disp_a = await _start_demo_bearer(client, "DISPATCH", workspace_code=ws_code)

        logout_resp = await client.post("/api/v1/auth/logout", headers=crew_a["_headers"])
        assert logout_resp.status_code == 200
        assert (
            await client.get(
                "/api/v1/auth/me", headers={"Authorization": f"Bearer {crew_a['access_token']}"}
            )
        ).status_code == 401
        assert (
            await client.get(
                "/api/v1/auth/me", headers={"Authorization": f"Bearer {disp_a['access_token']}"}
            )
        ).status_code == 200

        # Create a seeded full-lifecycle incident in ws_id so cleanup covers every FK table.
        hosp_a = await _start_demo_bearer(
            client, "HOSPITAL", workspace_code=ws_code, facility_fixture_key="HOSP_001"
        )
        crew_2 = await _start_demo_bearer(client, "CREW", workspace_code=ws_code)
        c2_hdr = crew_2["_headers"]
        h_hdr = hosp_a["_headers"]
        inc = (
            await client.post(
                "/api/v1/incidents",
                json={
                    "crew_id": crew_2["user"]["crew_id"],
                    "location_ref": "Andheri Station, Mumbai",
                },
                headers={**c2_hdr, "Idempotency-Key": f"cln-c-{uuid4()}"},
            )
        ).json()
        inc = (
            await client.post(
                f"/api/v1/incidents/{inc['id']}/intake",
                json={
                    "origin": "Andheri Station, Mumbai",
                    "pathway_code": "STEMI_SUSPECTED",
                    "acuity_code": "RED",
                    "observed_at": inc["created_at"],
                    "expected_state_version": inc["state_version"],
                },
                headers={**c2_hdr, "Idempotency-Key": f"cln-i-{uuid4()}"},
            )
        ).json()
        rnk = (
            await client.post(
                f"/api/v1/incidents/{inc['id']}/rank",
                json={
                    "expected_state_version": inc["state_version"],
                    "location_ref": "Andheri Station, Mumbai",
                },
                headers={**c2_hdr, "Idempotency-Key": f"cln-r-{uuid4()}"},
            )
        ).json()
        inc = (
            await client.post(
                f"/api/v1/incidents/{inc['id']}/destination",
                json={
                    "facility_id": hosp_a["user"]["facility_id"],
                    "expected_state_version": inc["state_version"],
                    "expected_destination_revision": inc["destination_revision"],
                },
                headers={**c2_hdr, "Idempotency-Key": f"cln-d-{uuid4()}"},
            )
        ).json()
        inc = (
            await client.post(
                f"/api/v1/incidents/{inc['id']}/en-route",
                json={"expected_state_version": inc["state_version"]},
                headers={**c2_hdr, "Idempotency-Key": f"cln-e-{uuid4()}"},
            )
        ).json()
        req = (
            await client.post(
                f"/api/v1/incidents/{inc['id']}/requests",
                json={
                    "facility_id": hosp_a["user"]["facility_id"],
                    "expected_state_version": inc["state_version"],
                    "expected_destination_revision": inc["destination_revision"],
                    "rank_snapshot_id": rnk["rank_snapshot_id"],
                },
                headers={**c2_hdr, "Idempotency-Key": f"cln-req-{uuid4()}"},
            )
        ).json()
        acc = await client.post(
            f"/api/v1/incidents/requests/{req['id']}/accept",
            json={
                "expected_request_version": req["version"],
                "expected_destination_revision": req["destination_revision"],
            },
            headers={**h_hdr, "Idempotency-Key": f"cln-acc-{uuid4()}"},
        )
        assert acc.status_code == 200

        # Expire workspace -> immediate 401 on /auth/me, /incidents, and join with its code.
        async with sessions.begin() as db:
            ws_obj = await db.get(DemoWorkspace, UUID(ws_id))
            assert ws_obj is not None
            ws_obj.expires_at = ws_obj.last_active_at - timedelta(seconds=10)

        assert (
            await client.get(
                "/api/v1/auth/me", headers={"Authorization": f"Bearer {disp_a['access_token']}"}
            )
        ).status_code == 401
        assert (
            await client.get(
                "/api/v1/incidents", headers={"Authorization": f"Bearer {disp_a['access_token']}"}
            )
        ).status_code == 401
        assert (
            await client.post(
                "/api/v1/auth/demo", json={"role": "DISPATCH", "workspace_code": ws_code}
            )
        ).status_code == 401

        # Cap = 1 when ws_id is expired triggers automatic purge and allows creating a fresh one;
        # a second active creation while ws_active stands returns 429 with Retry-After.
        monkeypatch.setattr(settings, "public_demo_max_active_workspaces", 1)
        ws_active = await _start_demo_bearer(client, "CREW")
        workspace_ids.append(ws_active["user"]["workspace_id"])
        async with sessions() as db:
            # Expired workspace + all its child rows were purged bottom-up!
            assert await db.get(DemoWorkspace, UUID(ws_id)) is None
            assert await db.get(Incident, UUID(inc["id"])) is None
            assert await db.get(Hold, UUID(acc.json()["hold_id"])) is None
            assert (
                await db.scalar(
                    select(IdempotencyRecord).where(
                        IdempotencyRecord.actor_id == UUID(crew_2["user"]["id"])
                    )
                )
            ) is None
            assert (
                await db.scalar(
                    select(IncidentEvent).where(IncidentEvent.incident_id == UUID(inc["id"]))
                )
            ) is None
            assert (
                await db.scalar(select(Outbox).where(Outbox.incident_id == UUID(inc["id"])))
            ) is None
            assert (
                await db.scalar(
                    select(RankSnapshot).where(RankSnapshot.incident_id == UUID(inc["id"]))
                )
            ) is None
            assert (
                await db.scalar(
                    select(ClinicalPayload).where(ClinicalPayload.incident_id == UUID(inc["id"]))
                )
            ) is None
            assert (
                await db.scalar(
                    select(HospitalRequest).where(HospitalRequest.incident_id == UUID(inc["id"]))
                )
            ) is None
            assert (
                await db.scalar(
                    select(HoldAllocation).where(
                        HoldAllocation.hold_id == UUID(acc.json()["hold_id"])
                    )
                )
            ) is None
            assert (
                await db.scalar(select(Facility).where(Facility.workspace_id == UUID(ws_id)))
            ) is None
            assert (await db.scalar(select(Crew).where(Crew.workspace_id == UUID(ws_id)))) is None
            # Audit row remains intact with nullified actor_id.
            audit_rows = list(
                await db.scalars(select(Audit).where(Audit.target_ref == str(inc["id"])))
            )
            assert all(row.actor_id is None for row in audit_rows)

        # Active workspace cap returns 429 with Retry-After.
        cap_blocked = await client.post("/api/v1/auth/demo", json={"role": "CREW"})
        assert cap_blocked.status_code == 429
        assert int(cap_blocked.headers["retry-after"]) >= 1

        # Rate limiter enforces bounded sliding window with Retry-After.
        monkeypatch.setattr(settings, "public_demo_max_active_workspaces", 50)
        monkeypatch.setattr(settings, "public_demo_create_rate_limit", 1)
        monkeypatch.setattr(settings, "public_demo_join_rate_limit", 1)
        public_demo_rate_limiter.reset()

        ok_create = await client.post("/api/v1/auth/demo", json={"role": "CREW"})
        assert ok_create.status_code == 200
        workspace_ids.append(ok_create.json()["user"]["workspace_id"])
        limited_create = await client.post("/api/v1/auth/demo", json={"role": "CREW"})
        assert limited_create.status_code == 429
        assert int(limited_create.headers["retry-after"]) >= 1

        ok_join = await client.post(
            "/api/v1/auth/demo",
            json={"role": "DISPATCH", "workspace_code": ok_create.json()["user"]["workspace_code"]},
        )
        assert ok_join.status_code == 200
        limited_join = await client.post(
            "/api/v1/auth/demo",
            json={"role": "HOSPITAL", "workspace_code": ok_create.json()["user"]["workspace_code"]},
        )
        assert limited_join.status_code == 429
        assert int(limited_join.headers["retry-after"]) >= 1
    finally:
        await _cleanup_workspaces(test_engine, workspace_ids)


@pytest.mark.asyncio
async def test_concurrent_workspace_creation_respects_active_cap_atomically(
    test_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
):
    """Concurrent PostgreSQL creations cannot exceed public_demo_max_active_workspaces."""
    monkeypatch.setattr(settings, "public_demo_max_active_workspaces", 3)
    monkeypatch.setattr(settings, "public_demo_create_rate_limit", 50)
    workspace_ids: list[str] = []
    sessions = async_sessionmaker(test_engine, expire_on_commit=False)

    async def _create_one():
        async with _isolated_client(test_engine) as c:
            return await c.post("/api/v1/auth/demo", json={"role": "CREW"})

    try:
        responses = await asyncio.gather(*[_create_one() for _ in range(12)])
        statuses = [r.status_code for r in responses]
        for r in responses:
            if r.status_code == 200:
                workspace_ids.append(r.json()["user"]["workspace_id"])

        assert statuses.count(200) == 3, statuses
        assert statuses.count(429) == 9, statuses

        async with sessions() as db:
            db_count = (
                await db.scalar(
                    select(func.count())
                    .select_from(DemoWorkspace)
                    .where(DemoWorkspace.active.is_(True))
                )
            ) or 0
        assert db_count == 3
    finally:
        await _cleanup_workspaces(test_engine, workspace_ids)


def _fake_request(peer_ip: str, xff: str | None = None) -> StarletteRequest:
    headers = []
    if xff is not None:
        headers.append((b"x-forwarded-for", xff.encode("latin-1")))
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/auth/demo",
        "headers": headers,
        "client": (peer_ip, 443),
    }
    return StarletteRequest(scope)


@pytest.mark.asyncio
async def test_trusted_proxy_headers_prevent_ip_spoofing_and_handle_render_vercel(
    client: AsyncClient, test_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
):
    """Client IP resolution ignores untrusted forwarded headers and walks trusted proxies right-to-left."""
    # Direct connection (trust_proxy_headers=False) ignores spoofed headers.
    monkeypatch.setattr(settings, "trust_proxy_headers", False)
    assert (
        client_rate_limit_key(_fake_request("198.51.100.5", "1.2.3.4, 5.6.7.8")) == "198.51.100.5"
    )

    # Untrusted peer (not in trusted_proxy_cidrs) ignores forwarded headers even when enabled.
    monkeypatch.setattr(settings, "trust_proxy_headers", True)
    assert client_rate_limit_key(_fake_request("198.51.100.5", "8.8.8.8")) == "198.51.100.5"

    # Trusted Render internal proxy skips right-side trusted proxy hops and ignores left spoofing.
    assert (
        client_rate_limit_key(_fake_request("10.20.30.40", "1.1.1.1, 203.0.113.77"))
        == "203.0.113.77"
    )
    assert (
        client_rate_limit_key(_fake_request("100.64.1.5", "9.9.9.9, ::ffff:203.0.113.9, 10.0.0.2"))
        == "203.0.113.9"
    )
    # Malformed XFF token falls back safely to last verified proxy peer.
    assert client_rate_limit_key(_fake_request("10.0.0.2", "1.2.3.4, bad-token")) == "10.0.0.2"

    # Explicit CDN/Vercel proxy CIDR strip works right-to-left without exposing /0 wildcard.
    monkeypatch.setattr(
        settings,
        "trusted_proxy_cidrs_raw",
        "10.0.0.0/8,100.64.0.0/10,203.0.113.0/24",
    )
    assert (
        client_rate_limit_key(_fake_request("10.0.0.2", "8.8.8.8, 198.51.100.99, 203.0.113.10"))
        == "198.51.100.99"
    )
    with pytest.raises(ValueError, match="wildcard /0"):
        Settings(_env_file=None, trusted_proxy_cidrs="0.0.0.0/0")

    # End-to-end rate limit bypass check: rotating spoofed XFF cannot evade create limit.
    monkeypatch.setattr(settings, "trust_proxy_headers", False)
    monkeypatch.setattr(settings, "public_demo_create_rate_limit", 1)
    workspace_ids: list[str] = []
    try:
        first = await client.post(
            "/api/v1/auth/demo",
            json={"role": "CREW"},
            headers={"X-Forwarded-For": "1.1.1.1"},
        )
        assert first.status_code == 200
        workspace_ids.append(first.json()["user"]["workspace_id"])
        bypass_attempt = await client.post(
            "/api/v1/auth/demo",
            json={"role": "CREW"},
            headers={"X-Forwarded-For": "2.2.2.2"},
        )
        assert bypass_attempt.status_code == 429
    finally:
        await _cleanup_workspaces(test_engine, workspace_ids)


@pytest.mark.asyncio
async def test_per_workspace_incident_limit_and_mutation_rate_limits(
    client: AsyncClient, test_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
):
    """Per-workspace incident cap holds concurrently and mutation rate limits protect demo endpoints."""
    monkeypatch.setattr(settings, "public_demo_max_incidents_per_workspace", 2)
    monkeypatch.setattr(settings, "public_demo_mutation_rate_limit", 50)
    monkeypatch.setattr(settings, "public_demo_workspace_mutation_rate_limit", 100)
    workspace_ids: list[str] = []

    try:
        crew_a = await _start_demo_bearer(client, "CREW", crew_label="Ambulance 101")
        ws_a = crew_a["user"]["workspace_id"]
        code_a = crew_a["user"]["workspace_code"]
        workspace_ids.append(ws_a)
        crew_a2 = await _start_demo_bearer(
            client, "CREW", workspace_code=code_a, crew_label="Ambulance 102"
        )
        ws_b = await _start_demo_bearer(client, "CREW", crew_label="Ambulance 101")
        workspace_ids.append(ws_b["user"]["workspace_id"])

        async def _create_inc(actor: dict, idx: int, idem: str | None = None):
            csrf = actor["_headers"]["X-CSRF-Token"]
            hdrs = {
                "Authorization": actor["_headers"]["Authorization"],
                "X-CSRF-Token": csrf,
                "Cookie": f"pranaroute_csrf={csrf}",
                "Idempotency-Key": idem or f"cap-{idx}-{uuid4()}",
            }
            async with _isolated_client(test_engine) as c:
                return await c.post(
                    "/api/v1/incidents",
                    json={"crew_id": actor["user"]["crew_id"], "location_ref": f"Spot {idx}"},
                    headers=hdrs,
                )

        # First create one incident deterministically to test idempotent replay at cap,
        # then race 4 concurrent creations across two crews in the same workspace.
        first_inc = await _create_inc(crew_a, 1, idem="replay-key-1")
        assert first_inc.status_code == 201

        results = await asyncio.gather(
            _create_inc(crew_a, 2),
            _create_inc(crew_a2, 3),
            _create_inc(crew_a2, 4),
            _create_inc(crew_a, 5),
        )
        statuses = [r.status_code for r in results]
        assert statuses.count(201) == 1, statuses
        assert statuses.count(429) == 3, statuses

        replay = await _create_inc(crew_a, 1, idem="replay-key-1")
        assert replay.status_code == 201
        assert replay.json()["id"] == first_inc.json()["id"]

        # Unrelated Workspace B retains its own incident budget.
        b_inc = await _create_inc(ws_b, 10)
        assert b_inc.status_code == 201

        # Pick an already-created incident and verify mutation rate limits trigger cleanly.
        inc_a = first_inc.json()
        public_demo_rate_limiter.reset()
        monkeypatch.setattr(settings, "trust_proxy_headers", True)
        monkeypatch.setattr(settings, "public_demo_mutation_rate_limit", 2)
        monkeypatch.setattr(settings, "public_demo_workspace_mutation_rate_limit", 3)
        monkeypatch.setattr(settings, "public_demo_mutation_window_seconds", 60)

        actor_for_inc = crew_a if inc_a["crew_id"] == crew_a["user"]["crew_id"] else crew_a2
        actor_hdr = {**actor_for_inc["_headers"], "X-Forwarded-For": "203.0.113.10"}
        disp_a = await _start_demo_bearer(client, "DISPATCH", workspace_code=code_a)
        disp_hdr = {**disp_a["_headers"], "X-Forwarded-For": "203.0.113.20"}

        m1 = await client.post(
            f"/api/v1/incidents/{inc_a['id']}/intake",
            json={
                "origin": inc_a["location_ref"],
                "pathway_code": "STEMI_SUSPECTED",
                "acuity_code": "RED",
                "observed_at": inc_a["created_at"],
                "expected_state_version": inc_a["state_version"],
            },
            headers={**actor_hdr, "Idempotency-Key": f"mut1-{uuid4()}"},
        )
        assert m1.status_code == 200, m1.text

        m2 = await client.post(
            f"/api/v1/incidents/{inc_a['id']}/vitals",
            json={
                "sample_id": str(uuid4()),
                "observation_time": inc_a["created_at"],
                "vitals": {"heart_rate": 80},
                "expected_state_version": m1.json()["state_version"],
            },
            headers={**actor_hdr, "Idempotency-Key": f"mut2-{uuid4()}"},
        )
        assert m2.status_code == 200, m2.text

        # Third mutation by same client hits per-client mutation limit (2).
        m3 = await client.post(
            f"/api/v1/incidents/{inc_a['id']}/vitals",
            json={
                "sample_id": str(uuid4()),
                "observation_time": inc_a["created_at"],
                "vitals": {"heart_rate": 82},
                "expected_state_version": m2.json()["state_version"],
            },
            headers={**actor_hdr, "Idempotency-Key": f"mut3-{uuid4()}"},
        )
        assert m3.status_code == 429
        assert int(m3.headers["retry-after"]) >= 1

        # Reads/polling stay unthrottled when mutation budget is saturated.
        assert (
            await client.get(
                f"/api/v1/incidents/{inc_a['id']}/snapshot",
                headers=actor_hdr,
            )
        ).status_code == 200

        # A peer actor from a distinct IP in Workspace A uses the 3rd workspace mutation slot;
        # rejected m3 did not burn the shared workspace budget, and 4th hits ws cap.
        m4 = await client.post(
            f"/api/v1/incidents/{inc_a['id']}/rank",
            json={
                "expected_state_version": m2.json()["state_version"],
                "location_ref": inc_a["location_ref"],
            },
            headers={**disp_hdr, "Idempotency-Key": f"mut4-{uuid4()}"},
        )
        assert m4.status_code == 201, m4.text

        m5 = await client.post(
            f"/api/v1/incidents/{inc_a['id']}/rank",
            json={
                "expected_state_version": m2.json()["state_version"],
                "location_ref": inc_a["location_ref"],
            },
            headers={**disp_hdr, "Idempotency-Key": f"mut5-{uuid4()}"},
        )
        assert m5.status_code == 429
        assert int(m5.headers["retry-after"]) >= 1
    finally:
        await _cleanup_workspaces(test_engine, workspace_ids)


@pytest.mark.asyncio
async def test_hosted_defaults_disable_public_demo_unless_explicitly_enabled(
    client: AsyncClient, test_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
):
    """Hosted staging/production default public demo off unless explicitly enabled."""
    assert Settings(_env_file=None, app_env="staging").public_demo_auth_enabled is False
    assert Settings(_env_file=None, app_env="production").public_demo_auth_enabled is False
    assert Settings(_env_file=None, app_env="demo").public_demo_auth_enabled is True
    assert Settings(_env_file=None, app_env="test").public_demo_auth_enabled is True
    assert (
        Settings(
            _env_file=None, app_env="staging", public_demo_auth_enabled="true"
        ).public_demo_auth_enabled
        is True
    )

    workspace_ids: list[str] = []
    try:
        sess = await _start_demo_bearer(client, "CREW")
        workspace_ids.append(sess["user"]["workspace_id"])

        monkeypatch.setattr(settings, "public_demo_auth_enabled", False)
        opts = await client.get("/api/v1/auth/demo/options")
        assert opts.status_code == 200
        assert opts.json()["enabled"] is False

        create_denied = await client.post("/api/v1/auth/demo", json={"role": "CREW"})
        assert create_denied.status_code == 403

        existing_me = await client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {sess['access_token']}"}
        )
        assert existing_me.status_code == 401
    finally:
        monkeypatch.setattr(settings, "public_demo_auth_enabled", True)
        await _cleanup_workspaces(test_engine, workspace_ids)


@pytest.mark.asyncio
async def test_downgrade_refuses_live_public_rows_and_purge_prepares_safe_rollback(
    client: AsyncClient, test_engine: AsyncEngine
):
    """Downgrade refuses while public data exists; full purge removes all public rows safely."""
    sessions = async_sessionmaker(test_engine, expire_on_commit=False)
    private_ids: dict[str, UUID] = {}
    workspace_ids: list[str] = []

    mig_path = (
        Path(__file__).resolve().parents[1]
        / "migrations"
        / "versions"
        / "a4f9c2d1e8b3_add_public_demo_workspaces.py"
    )
    spec = importlib.util.spec_from_file_location("mig_public_demo", mig_path)
    assert spec and spec.loader
    mig_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig_mod)

    try:
        # Create one private baseline user + crew + incident that must survive purge untouched.
        async with sessions.begin() as db:
            crew = Crew(demo_label=f"Ambulance Survive {uuid4().hex[:4]}")
            db.add(crew)
            await db.flush()
            priv_user = User(
                login=f"priv_survive_{uuid4().hex[:6]}",
                password_hash=hash_password("PrivateSurvive#2026"),
                role=UserRole.CREW,
                active=True,
                is_public_demo=False,
                workspace_id=None,
            )
            db.add(priv_user)
            await db.flush()
            db.add(CrewMember(crew_id=crew.id, user_id=priv_user.id, active=True))
            priv_inc = Incident(
                crew_id=crew.id,
                location_ref="Private Rollback Survive",
                simulated=True,
                workspace_id=None,
            )
            db.add(priv_inc)
            await db.flush()
            private_ids = {"crew_id": crew.id, "user_id": priv_user.id, "inc_id": priv_inc.id}

        # Create active public demo session + incident.
        pub = await _start_demo_bearer(client, "CREW")
        workspace_ids.append(pub["user"]["workspace_id"])
        inc_resp = await client.post(
            "/api/v1/incidents",
            json={"crew_id": pub["user"]["crew_id"], "location_ref": "Andheri Station, Mumbai"},
            headers={**pub["_headers"], "Idempotency-Key": f"rb-{uuid4()}"},
        )
        assert inc_resp.status_code == 201

        # Migration downgrade guard MUST refuse while public workspace rows exist.
        sync_url = test_engine.url.render_as_string(hide_password=False).replace(
            "+asyncpg", "+psycopg"
        )
        sync_engine = create_sync_engine(sync_url)
        try:
            with sync_engine.connect() as conn:
                with conn.begin() as tx:
                    mc = MigrationContext.configure(conn)
                    with Operations.context(mc):
                        with pytest.raises(RuntimeError, match="Unsafe downgrade aborted"):
                            mig_mod.downgrade()
                    tx.rollback()
        finally:
            sync_engine.dispose()

        # Execute full rollback purge -> zero public rows remain, private rows intact, auth fails.
        async with sessions.begin() as db:
            counts_before = await count_public_demo_records(db)
            assert counts_before["total"] > 0
            purged = await purge_all_public_demo_workspaces(db)
            assert purged >= 1
            counts_after = await count_public_demo_records(db)
            assert counts_after == {
                "workspaces": 0,
                "users": 0,
                "crews": 0,
                "facilities": 0,
                "incidents": 0,
                "total": 0,
            }
            assert await db.get(User, private_ids["user_id"]) is not None
            assert await db.get(Incident, private_ids["inc_id"]) is not None

        workspace_ids.clear()
        assert (
            await client.get(
                "/api/v1/auth/me", headers={"Authorization": f"Bearer {pub['access_token']}"}
            )
        ).status_code == 401
    finally:
        await _cleanup_workspaces(test_engine, workspace_ids)
        if private_ids:
            async with sessions.begin() as db:
                await db.execute(delete(Incident).where(Incident.id == private_ids["inc_id"]))
                await db.execute(
                    delete(CrewMember).where(CrewMember.crew_id == private_ids["crew_id"])
                )
                await db.execute(delete(Crew).where(Crew.id == private_ids["crew_id"]))
                await db.execute(delete(User).where(User.id == private_ids["user_id"]))
