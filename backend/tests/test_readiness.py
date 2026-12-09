"""Readiness and capability gate tests - T01, T02."""

from datetime import datetime, timedelta, timezone
from math import exp, log
from uuid import uuid4

import pytest

from app.models.facility import (
    Capability,
    EquipmentStatus,
    OperationalStatus,
    ServiceExistsStatus,
    StaffedStatus,
)
from app.repositories.facility import FacilityRepository
from app.repositories.readiness import ReadinessRepository


class TestCapabilityGate:
    """T01: Ineligible or unknown capability never represented as verified suitable."""

    @pytest.mark.asyncio
    async def test_unknown_capability_not_suitable(self, db_session, facility_no_cath):
        """Unknown capability should not be considered verified suitable."""
        repo = FacilityRepository(db_session)
        cap = await repo.get_capability(facility_no_cath.id, "CATH_LAB")
        assert cap is not None
        assert cap.exists_status != ServiceExistsStatus.EXISTS
        assert cap.staffed_status != StaffedStatus.STAFFED
        assert cap.operational_status != OperationalStatus.OPEN

    @pytest.mark.asyncio
    async def test_capable_facility_is_suitable(self, db_session, facility):
        """Capable facility should be suitable for STEMI pathway."""
        repo = FacilityRepository(db_session)
        cap = await repo.get_capability(facility.id, "CATH_LAB")
        assert cap.exists_status == ServiceExistsStatus.EXISTS
        assert cap.staffed_status == StaffedStatus.STAFFED
        assert cap.equipment_status == EquipmentStatus.AVAILABLE
        assert cap.operational_status == OperationalStatus.OPEN

    @pytest.mark.asyncio
    async def test_no_eligible_shows_exclusion_reasons(self, db_session, facility_no_cath):
        """Ineligible facility should have exclusion codes."""
        cap = await db_session.get(Capability, facility_no_cath.capabilities[0].id)
        exclusion_codes = []
        if cap.exists_status.value != "EXISTS":
            exclusion_codes.append("NO_CATH_LAB")
        if cap.staffed_status.value != "STAFFED":
            exclusion_codes.append("CATH_LAB_NOT_STAFFED")
        assert len(exclusion_codes) > 0


class TestReadinessForecast:
    """T02: Old-open and old-full predictions converge toward prior; age+ETA used."""

    @pytest.mark.asyncio
    async def test_p_arrival_uses_age_and_eta(
        self,
        db_session,
        facility,
    ):
        """Forecast should use age+ETA in decay calculation."""
        repo = ReadinessRepository(db_session)

        server_time = datetime.now(timezone.utc)
        source_time = server_time - timedelta(minutes=30)
        await repo.session.execute(
            __import__("sqlalchemy").text("""
                INSERT INTO readiness_reports
                (id, facility_id, resource_type, source, source_event_id,
                 source_version, observed_at, received_at, reporting_actor,
                 count, operational_status, simulated, disposition)
                VALUES
                (:id, :facility_id, 'CATH_LAB_SLOT', 'STAFF_PULSE', :source_event_id,
                 1, :observed_at, :received_at, 'test-actor', 2, 'OPEN', true, 'ACCEPTED')
            """),
            {
                "id": uuid4(),
                "facility_id": facility.id,
                "source_event_id": f"test-{uuid4()}",
                "observed_at": source_time,
                "received_at": server_time,
            },
        )

        open_arrival, quality, observed_at, source = await repo.calculate_p_arrival(
            facility.id,
            "CATH_LAB_SLOT",
            eta_minutes=15,
            server_time=server_time,
        )
        assert open_arrival == pytest.approx(0.725)
        assert quality == "HIGH"
        assert observed_at == source_time
        assert source == "STAFF_PULSE"
        later_arrival, _, _, _ = await repo.calculate_p_arrival(
            facility.id,
            "CATH_LAB_SLOT",
            eta_minutes=45,
            server_time=server_time,
        )
        assert later_arrival == pytest.approx(0.5 + 0.45 * exp(-log(2) * 75 / 45))
        assert 0.5 < later_arrival < open_arrival

        await repo.session.execute(
            __import__("sqlalchemy").text(
                "UPDATE readiness_reports SET count=0 WHERE facility_id=:facility_id"
            ),
            {"facility_id": facility.id},
        )
        full_arrival, _, _, _ = await repo.calculate_p_arrival(
            facility.id,
            "CATH_LAB_SLOT",
            eta_minutes=15,
            server_time=server_time,
        )
        assert full_arrival == pytest.approx(0.275)

    @pytest.mark.asyncio
    async def test_old_report_converges_to_prior(self, db_session, facility):
        """Old reports should converge toward prior (0.5)."""
        repo = ReadinessRepository(db_session)

        server_time = datetime.now(timezone.utc)

        # Very old report (2 hours ago)
        await repo.session.execute(
            __import__("sqlalchemy").text("""
                INSERT INTO readiness_reports
                (id, facility_id, resource_type, source, source_event_id,
                 source_version, observed_at, received_at, reporting_actor,
                 count, operational_status, simulated, disposition)
                VALUES
                (:id, :facility_id, 'CATH_LAB_SLOT', 'STAFF_PULSE', :source_event_id,
                 1, :observed_at, :received_at, 'test-actor', 10, 'OPEN', true, 'ACCEPTED')
            """),
            {
                "id": uuid4(),
                "facility_id": facility.id,
                "source_event_id": f"old-{uuid4()}",
                "observed_at": server_time - timedelta(hours=2),
                "received_at": server_time - timedelta(hours=2),
            },
        )
        await db_session.commit()

        p_old, quality_old, _, _ = await repo.calculate_p_arrival(
            facility.id, "CATH_LAB_SLOT", eta_minutes=15, server_time=server_time
        )

        # Old report + long ETA should converge toward prior (0.5)
        assert 0.3 <= p_old <= 0.7

        # Quality should be LOW for >90 min old
        assert quality_old in ("LOW", "UNKNOWN")

    @pytest.mark.asyncio
    async def test_missing_report_unknown_quality(self, db_session, facility):
        """Missing report should result in UNKNOWN quality."""
        repo = ReadinessRepository(db_session)

        p_arrival, quality, observed_at, source = await repo.calculate_p_arrival(
            facility.id,
            "NONEXISTENT_RESOURCE",
            eta_minutes=15,
            server_time=datetime.now(timezone.utc),
        )

        assert quality == "UNKNOWN"
        assert source == "NO_REPORT"
        assert observed_at is None
        assert p_arrival == 0.5  # Prior
