"""Readiness service for hospital capacity updates."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import get_server_time_utc
from app.core.errors import ForbiddenError
from app.models.facility import (
    ReadinessReport,
    ReadinessSource,
    ResourceCapacity,
)
from app.models.user import User
from app.repositories.coordination import CoordinationRepository
from app.repositories.events import EventRepository
from app.repositories.facility import FacilityRepository
from app.repositories.incident import IncidentRepository
from app.schemas.hospital import ReadinessReportRequest, ReadinessReportResponse


class ReadinessService:
    """Readiness reporting service."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.facility_repo = FacilityRepository(session)
        self.event_repo = EventRepository(session)
        self.coord_repo = CoordinationRepository(session)
        self.incident_repo = IncidentRepository(session)

    async def submit_readiness(
        self,
        facility_id: UUID,
        data: ReadinessReportRequest,
        actor: User,
    ) -> ReadinessReportResponse:
        """Submit readiness report (hospital staff pulse)."""
        # Verify actor owns this facility
        if actor.facility_id != facility_id:
            raise ForbiddenError("Cannot report for other facility")

        # Check for duplicate source_event_id
        existing = await self.session.execute(
            select(ReadinessReport).where(ReadinessReport.source_event_id == data.source_event_id)
        )
        if existing.scalar_one_or_none():
            return ReadinessReportResponse(
                id=existing.scalar_one().id,
                disposition="IGNORED",
                message="Duplicate source event ID",
            )

        # Submit report
        report = await self.facility_repo.submit_readiness_report(
            facility_id=facility_id,
            resource_type=data.resource_type,
            source=ReadinessSource.STAFF_PULSE,
            source_event_id=data.source_event_id,
            source_version=data.source_version,
            observed_at=data.observed_at,
            count=data.count,
            operational_status=data.operational_status,
            simulated=data.simulated,
            reporting_actor=f"staff:{actor.id}",
        )

        # Update capacity if count provided
        if data.count is not None:
            await self.facility_repo.update_capacity_from_report(
                facility_id=facility_id,
                resource_type=data.resource_type,
                staffed_free_count=data.count,
                operational_status=data.operational_status,
                report_id=report.id,
            )

        # The confirmed count is committed before the reconciliation: a
        # capacity writer must never hold the capacity lock while it locks an
        # incident (documented lock protocol).
        await self.session.commit()

        if data.count is not None:
            await self._reconcile_capacity_drop(facility_id, data.resource_type)

        return ReadinessReportResponse(
            id=report.id,
            disposition="ACCEPTED",
            message="Readiness report accepted",
        )

    async def _reconcile_capacity_drop(self, facility_id: UUID, resource_type: str) -> None:
        """Flag the holds that a capacity drop leaves uncovered.

        The risk is derived from the current state after the count is
        committed, and every affected incident is then reconciled on its own:
        incident lock first, then its hold.
        """
        server_time = await get_server_time_utc(self.session)
        incident_ids = await self.coord_repo.get_deficient_incident_ids(
            facility_id, resource_type, server_time
        )

        for incident_id in incident_ids:
            incident = await self.incident_repo.lock_incident(incident_id)
            if incident is None:
                continue

            flagged = await self.coord_repo.flag_incident_holds_at_risk(
                incident_id, resource_type, server_time
            )
            for hold in flagged:
                await self.incident_repo.add_event(
                    incident_id=incident_id,
                    event_type="hold.at_risk",
                    state_version=incident.state_version,
                    payload={
                        "hold_id": str(hold.id),
                        "facility_id": str(facility_id),
                        "resource_type": resource_type,
                        "reason": "CAPACITY_DROP",
                    },
                )

            await self.session.commit()

    async def get_facility_readiness(self, facility_id: UUID, actor: User) -> list[dict]:
        """Get latest readiness for facility (hospital view)."""
        if actor.facility_id != facility_id:
            raise ForbiddenError("Cannot view other facility readiness")

        # Get all resource capacities with latest reports
        capacities = await self.session.execute(
            select(ResourceCapacity).where(ResourceCapacity.facility_id == facility_id)
        )
        results = []
        for cap in capacities.scalars().all():
            report = await self.facility_repo.get_latest_readiness(facility_id, cap.resource_type)
            results.append(
                {
                    "resource_type": cap.resource_type,
                    "staffed_free_count": cap.staffed_free_count,
                    "operational_status": cap.operational_status.value,
                    "observed_at": cap.observed_at.isoformat(),
                    "version": cap.version,
                    "latest_report": {
                        "source": report.source.value if report else None,
                        "observed_at": report.observed_at.isoformat()
                        if report and report.observed_at
                        else None,
                        "received_at": report.received_at.isoformat() if report else None,
                        "count": report.count if report else None,
                        "operational_status": report.operational_status.value if report else None,
                    }
                    if report
                    else None,
                }
            )
        return results
