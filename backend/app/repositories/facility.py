from datetime import datetime
"""Facility repository."""

from typing import Optional, List
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func
from sqlalchemy.orm import selectinload

from app.models.facility import (
    Facility,
    Capability,
    ResourceCapacity,
    ReadinessReport,
    StabilizationStatus,
    OperationalStatus,
    ReadinessSource,
    ReadinessDisposition,
)
from app.models.coordination import Request, RequestState
from app.repositories.base import BaseRepository


class FacilityRepository(BaseRepository[Facility]):
    """Facility repository with specialized queries."""

    def __init__(self, session: AsyncSession):
        super().__init__(Facility, session)

    async def get_with_capabilities(self, id: UUID) -> Optional[Facility]:
        """Get facility with capabilities and capacities."""
        result = await self.session.execute(
            select(Facility)
            .options(
                selectinload(Facility.capabilities),
                selectinload(Facility.resource_capacities),
            )
            .where(Facility.id == id)
        )
        return result.scalar_one_or_none()

    async def list_eligible_for_pathway(
        self,
        pathway_code: str,
        stabilization_required: bool = False,
    ) -> List[Facility]:
        """List facilities eligible for a clinical pathway."""
        # This is a simplified version - in reality, this would check
        # capability service codes against pathway requirements
        stmt = select(Facility).where(Facility.simulated == True)

        if stabilization_required:
            stmt = stmt.where(Facility.stabilization_status == StabilizationStatus.CAPABLE)

        result = await self.session.execute(stmt.order_by(Facility.display_name))
        return list(result.scalars().all())

    async def get_capability(
        self, facility_id: UUID, service_code: str
    ) -> Optional[Capability]:
        """Get capability for facility and service."""
        result = await self.session.execute(
            select(Capability).where(
                Capability.facility_id == facility_id,
                Capability.service_code == service_code,
            )
        )
        return result.scalar_one_or_none()

    async def get_resource_capacity(
        self, facility_id: UUID, resource_type: str
    ) -> Optional[ResourceCapacity]:
        """Get resource capacity for facility and resource type."""
        result = await self.session.execute(
            select(ResourceCapacity).where(
                ResourceCapacity.facility_id == facility_id,
                ResourceCapacity.resource_type == resource_type,
            )
        )
        return result.scalar_one_or_none()

    async def lock_resource_capacities(
        self, facility_resource_pairs: List[tuple[UUID, str]]
    ) -> List[ResourceCapacity]:
        """Lock multiple resource capacity rows in deterministic order."""
        if not facility_resource_pairs:
            return []

        # Sort by facility_id, resource_type for deterministic lock order
        sorted_pairs = sorted(facility_resource_pairs, key=lambda x: (str(x[0]), x[1]))

        conditions = [
            (ResourceCapacity.facility_id == fid) & (ResourceCapacity.resource_type == rtype)
            for fid, rtype in sorted_pairs
        ]

        stmt = select(ResourceCapacity).where(or_(*conditions)).with_for_update()
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_latest_readiness(
        self, facility_id: UUID, resource_type: str
    ) -> Optional[ReadinessReport]:
        """Get latest accepted readiness report for facility/resource."""
        result = await self.session.execute(
            select(ReadinessReport)
            .where(
                ReadinessReport.facility_id == facility_id,
                ReadinessReport.resource_type == resource_type,
                ReadinessReport.disposition == ReadinessDisposition.ACCEPTED,
            )
            .order_by(ReadinessReport.received_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_readiness_history(
        self, facility_id: UUID, resource_type: str, limit: int = 10
    ) -> List[ReadinessReport]:
        """Get readiness report history for facility/resource."""
        result = await self.session.execute(
            select(ReadinessReport)
            .where(
                ReadinessReport.facility_id == facility_id,
                ReadinessReport.resource_type == resource_type,
            )
            .order_by(ReadinessReport.received_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def submit_readiness_report(
        self,
        facility_id: UUID,
        resource_type: str,
        source: ReadinessSource,
        source_event_id: str,
        source_version: int,
        observed_at: Optional[datetime],
        count: Optional[int],
        operational_status: OperationalStatus,
        simulated: bool,
        reporting_actor: str,
    ) -> ReadinessReport:
        """Submit a new readiness report."""
        from datetime import datetime, timezone

        report = ReadinessReport(
            facility_id=facility_id,
            resource_type=resource_type,
            source=source,
            source_event_id=source_event_id,
            source_version=source_version,
            observed_at=observed_at,
            received_at=datetime.now(timezone.utc),
            reporting_actor=reporting_actor,
            count=count,
            operational_status=operational_status,
            simulated=simulated,
            disposition=ReadinessDisposition.ACCEPTED,
        )
        self.session.add(report)
        await self.session.flush()
        return report

    async def update_capacity_from_report(
        self,
        facility_id: UUID,
        resource_type: str,
        staffed_free_count: int,
        operational_status: OperationalStatus,
        report_id: UUID,
    ) -> ResourceCapacity:
        """Update resource capacity from accepted report."""
        capacity = await self.get_resource_capacity(facility_id, resource_type)
        if not capacity:
            capacity = ResourceCapacity(
                facility_id=facility_id,
                resource_type=resource_type,
                staffed_free_count=staffed_free_count,
                operational_status=operational_status,
                observed_at=datetime.now(timezone.utc),
                report_id=report_id,
                version=1,
            )
            self.session.add(capacity)
        else:
            capacity.staffed_free_count = staffed_free_count
            capacity.operational_status = operational_status
            capacity.observed_at = datetime.now(timezone.utc)
            capacity.report_id = report_id
            capacity.version += 1
        await self.session.flush()
        return capacity


# Import datetime at top level
from datetime import datetime, timezone