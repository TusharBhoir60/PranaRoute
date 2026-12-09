"""T01, T03 and T13 exercise the real ranking pipeline against PostgreSQL."""

from datetime import datetime, timezone

import pytest

from app.models.facility import ServiceExistsStatus
from app.models.incident import RankSnapshot
from app.schemas.ranking import RankRequest
from app.services.ranking import RankingService

ORIGIN = "Andheri Station, Mumbai"


async def _rank(session, incident):
    await session.flush()
    return await RankingService(session).rank_hospitals(
        incident.id,
        RankRequest(
            expected_state_version=incident.state_version, location_ref=incident.location_ref
        ),
    )


@pytest.mark.asyncio
async def test_unknown_capability_is_excluded_even_with_available_route(
    db_session,
    incident_en_route,
    facility,
):
    incident_en_route.location_ref = ORIGIN
    facility.fixture_key = "HOSP_001"
    facility.capabilities[0].exists_status = ServiceExistsStatus.UNKNOWN

    response = await _rank(db_session, incident_en_route)
    assert not response.ranked
    assert response.fallback == "MANUAL_COORDINATION"
    excluded = next(row for row in response.excluded if row.facility_id == facility.id)
    assert excluded.exclusion_codes == ["CATH_LAB_UNVERIFIED"]


@pytest.mark.asyncio
async def test_fixture_closure_and_missing_route_never_fabricate_eta(
    db_session,
    incident_en_route,
    facility,
    monkeypatch,
):
    fixture_time = datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)

    async def fixture_clock(session):  # noqa: ARG001
        return fixture_time

    monkeypatch.setattr("app.services.ranking.get_server_time_utc", fixture_clock)
    incident_en_route.location_ref = ORIGIN
    facility.fixture_key = "HOSP_002"
    available = await _rank(db_session, incident_en_route)
    result = next(row for row in available.ranked if row.facility_id == facility.id)
    assert result.travel_minutes == 16
    assert result.route_source == "fixture"
    assert result.route_restriction_version == "1.0"
    assert result.ett_minutes is None  # No inter-facility fixture.
    snapshot = await db_session.get(RankSnapshot, available.rank_snapshot_id)
    assert snapshot.ranked[0]["facility_id"] == str(facility.id)
    assert snapshot.ranked[0]["travel_minutes"] == 16

    fixture_time = fixture_time.replace(hour=11)
    for origin in (ORIGIN, "No fixture route"):
        incident_en_route.location_ref = origin
        unavailable = await _rank(db_session, incident_en_route)
        assert not unavailable.ranked
        assert unavailable.fallback == "MANUAL_COORDINATION"
        excluded = next(row for row in unavailable.excluded if row.facility_id == facility.id)
        assert excluded.exclusion_codes == ["NO_ROUTE"]
