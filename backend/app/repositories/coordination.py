"""Coordination repository for requests, holds, and allocations."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.clock import get_server_time_utc
from app.models.coordination import (
    Hold,
    HoldAllocation,
    HoldState,
    Request,
    RequestKind,
    RequestState,
)
from app.models.facility import OperationalStatus, ResourceCapacity


class CoordinationRepository:
    """Repository for coordination operations with proper locking."""

    def __init__(self, session: AsyncSession):
        self.session = session

    # Request operations
    async def create_request(
        self,
        incident_id: UUID,
        facility_id: UUID,
        destination_revision: int,
        kind: RequestKind,
        bundle: dict[str, Any],
        expires_at: datetime,
        rank_snapshot_id: UUID | None = None,
    ) -> Request:
        """Create a new request."""
        request = Request(
            incident_id=incident_id,
            facility_id=facility_id,
            destination_revision=destination_revision,
            state=RequestState.PENDING,
            kind=kind,
            bundle=bundle,
            expires_at=expires_at,
            version=1,
            rank_snapshot_id=rank_snapshot_id,
        )
        self.session.add(request)
        await self.session.flush()
        return request

    async def get_request(self, id: UUID) -> Request | None:
        """Get request by ID."""
        result = await self.session.execute(select(Request).where(Request.id == id))
        return result.scalar_one_or_none()

    async def lock_request(self, id: UUID) -> Request | None:
        """Lock request for update."""
        result = await self.session.execute(
            select(Request)
            .where(Request.id == id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def get_pending_request_for_incident(self, incident_id: UUID) -> Request | None:
        """Get pending request for incident (locked)."""
        result = await self.session.execute(
            select(Request)
            .where(Request.incident_id == incident_id, Request.state == RequestState.PENDING)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def get_requests_for_facility(
        self, facility_id: UUID, states: list[RequestState] | None = None
    ) -> list[Request]:
        """Get requests for a facility."""
        stmt = select(Request).where(Request.facility_id == facility_id)
        if states:
            stmt = stmt.where(Request.state.in_(states))
        result = await self.session.execute(stmt.order_by(Request.created_at.desc()))
        return list(result.scalars().all())

    async def update_request_state(
        self,
        request: Request,
        state: RequestState,
        reason_code: str | None = None,
        response_actor: str | None = None,
    ) -> Request:
        """Update request state."""
        request.state = state
        request.version += 1
        if reason_code:
            request.reason_code = reason_code
        if response_actor:
            request.response_actor = response_actor
        request.responded_at = await get_server_time_utc(self.session)
        await self.session.flush()
        return request

    async def cancel_open_requests(self, incident_id: UUID, reason: str) -> list[Request]:
        rows = await self.session.scalars(
            select(Request)
            .where(
                Request.incident_id == incident_id,
                Request.state.in_((RequestState.PENDING, RequestState.ACCEPTED_OFFER)),
            )
            .order_by(Request.id)
            .with_for_update()
        )
        requests = list(rows)
        for request in requests:
            await self.update_request_state(request, RequestState.CANCELLED, reason_code=reason)
        return requests

    # Hold operations
    async def create_hold(
        self,
        incident_id: UUID,
        facility_id: UUID,
        request_id: UUID,
        expires_at: datetime,
    ) -> Hold:
        """Create hold. Allocations are written by `allocate_bundle`."""
        hold = Hold(
            incident_id=incident_id,
            facility_id=facility_id,
            request_id=request_id,
            state=HoldState.ACTIVE,
            expires_at=expires_at,
            version=1,
        )
        self.session.add(hold)
        await self.session.flush()
        return hold

    async def get_hold(self, id: UUID) -> Hold | None:
        """Get hold by ID."""
        result = await self.session.execute(select(Hold).where(Hold.id == id))
        return result.scalar_one_or_none()

    async def lock_hold(self, id: UUID) -> Hold | None:
        """Lock hold for update."""
        result = await self.session.execute(
            select(Hold)
            .where(Hold.id == id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def get_active_hold_for_incident(self, incident_id: UUID) -> Hold | None:
        """Get active hold for incident (locked)."""
        result = await self.session.execute(
            select(Hold)
            .where(Hold.incident_id == incident_id, Hold.state == HoldState.ACTIVE)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def get_active_holds_for_facility(self, facility_id: UUID) -> list[Hold]:
        """Get active holds for facility."""
        result = await self.session.execute(
            select(Hold).where(Hold.facility_id == facility_id, Hold.state == HoldState.ACTIVE)
        )
        return list(result.scalars().all())

    async def get_hold_with_allocations(self, id: UUID) -> Hold | None:
        """Get hold with allocations loaded."""
        result = await self.session.execute(
            select(Hold).options(selectinload(Hold.allocations)).where(Hold.id == id)
        )
        return result.scalar_one_or_none()

    async def update_hold_state(
        self,
        hold: Hold,
        state: HoldState,
        ended_at: datetime | None = None,
    ) -> Hold:
        """Update hold state."""
        hold.state = state
        hold.version += 1
        if ended_at:
            hold.ended_at = ended_at
        await self.session.flush()
        return hold

    async def renew_hold(self, hold: Hold, new_expires_at: datetime) -> Hold:
        """Renew hold expiry."""
        hold.expires_at = new_expires_at
        hold.version += 1
        await self.session.flush()
        return hold

    # Capacity operations with locking
    async def lock_capacities_for_bundle(
        self, facility_id: UUID, resource_types: list[str]
    ) -> list[ResourceCapacity]:
        """Lock capacity rows for a bundle in deterministic order."""
        if not resource_types:
            return []

        stmt = (
            select(ResourceCapacity)
            .where(
                ResourceCapacity.facility_id == facility_id,
                ResourceCapacity.resource_type.in_(resource_types),
            )
            .order_by(ResourceCapacity.facility_id, ResourceCapacity.resource_type)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def calculate_allocatable(
        self, facility_id: UUID, resource_type: str, server_time: datetime
    ) -> int:
        """Calculate allocatable units for a resource.

        allocatable = max(0, latest_confirmed_staffed_free_count - active_unconsumed_hold_units)
        Expired holds are excluded immediately.
        """
        # Get current capacity
        capacity = await self.session.execute(
            select(ResourceCapacity).where(
                ResourceCapacity.facility_id == facility_id,
                ResourceCapacity.resource_type == resource_type,
            )
        )
        capacity_row = capacity.scalar_one_or_none()
        if not capacity_row or capacity_row.operational_status != OperationalStatus.OPEN:
            return 0

        free = capacity_row.staffed_free_count

        # Count active, unexpired holds for this resource
        holds = await self.session.execute(
            select(func.coalesce(func.sum(HoldAllocation.units), 0))
            .join(Hold, HoldAllocation.hold_id == Hold.id)
            .where(
                Hold.facility_id == facility_id,
                HoldAllocation.resource_type == resource_type,
                Hold.state == HoldState.ACTIVE,
                Hold.expires_at > server_time,
            )
        )
        held_units = holds.scalar_one() or 0

        return max(0, free - held_units)

    async def check_bundle_available(
        self, facility_id: UUID, bundle: dict[str, Any], server_time: datetime
    ) -> bool:
        """Check if all bundle resources are available."""
        for resource_type, units in bundle.items():
            allocatable = await self.calculate_allocatable(facility_id, resource_type, server_time)
            if allocatable < units:
                return False
        return bool(bundle)

    async def allocate_bundle(
        self,
        hold: Hold,
        bundle: dict[str, Any],
    ) -> list[HoldAllocation]:
        """Record bundle allocations for a hold.

        Per DATABASE_SCHEMA.md the confirmed staffed free count still includes
        units held pre-arrival, so allocation does NOT decrement the count.
        `allocatable = max(0, free - active unexpired hold units)` is derived
        at read time, which keeps expiry correctness independent of any
        sweeper. Free count is decremented only at actual handover.
        """
        allocations = []
        for resource_type, units in bundle.items():
            alloc = HoldAllocation(
                hold_id=hold.id,
                facility_id=hold.facility_id,
                resource_type=resource_type,
                units=units,
            )
            self.session.add(alloc)
            allocations.append(alloc)

        await self.session.flush()
        return allocations

    async def release_hold_capacity(self, hold: Hold) -> None:
        """Release a hold. The confirmed free count is unchanged.

        Held units were never removed from the confirmed free count, so
        releasing a hold restores allocatable capacity implicitly.
        """
        await self.end_hold(hold, HoldState.RELEASED)

    async def lock_hold_capacities(self, hold: Hold) -> list[ResourceCapacity]:
        resource_types = list(
            await self.session.scalars(
                select(HoldAllocation.resource_type).where(HoldAllocation.hold_id == hold.id)
            )
        )
        return await self.lock_capacities_for_bundle(hold.facility_id, resource_types)

    async def end_hold(self, hold: Hold, state: HoldState) -> None:
        await self.lock_hold_capacities(hold)
        ended_at = await get_server_time_utc(self.session)
        if ended_at >= hold.expires_at:
            state = HoldState.EXPIRED
        await self.update_hold_state(hold, state, ended_at)

    async def consume_hold_capacity(self, hold: Hold) -> bool:
        """Consume a hold at handover (decrement confirmed free exactly once).

        Returns True when the confirmed free count was decremented, False when
        there was not enough confirmed free count. In the False case nothing is
        decremented and the hold is not marked CONSUMED: an unreconciled
        handover is recorded explicitly instead of a fake consumption.
        """
        result = await self.session.execute(
            select(HoldAllocation).where(HoldAllocation.hold_id == hold.id)
        )
        allocations = list(result.scalars().all())
        if not allocations:
            return False

        # Lock every affected capacity row in deterministic order and verify
        # the whole bundle before changing anything (all-or-nothing).
        capacities = {
            row.resource_type: row
            for row in await self.lock_capacities_for_bundle(
                hold.facility_id, [alloc.resource_type for alloc in allocations]
            )
        }
        server_time = await get_server_time_utc(self.session)
        if server_time >= hold.expires_at:
            return False
        for alloc in allocations:
            capacity_row = capacities.get(alloc.resource_type)
            if not capacity_row or capacity_row.staffed_free_count < alloc.units:
                return False

        for alloc in allocations:
            capacity_row = capacities[alloc.resource_type]
            capacity_row.staffed_free_count -= alloc.units
            capacity_row.version += 1
            capacity_row.observed_at = server_time

        hold.state = HoldState.CONSUMED
        hold.ended_at = server_time
        hold.version += 1
        await self.session.flush()
        return True

    async def get_deficient_incident_ids(
        self,
        facility_id: UUID,
        resource_type: str,
        server_time: datetime,
    ) -> list[UUID]:
        """Incidents whose active holds claim a resource with too little capacity.

        This is an aggregate read without row locks: the confirmed count is
        already committed, the risk is derived from the current state, and the
        affected incidents are reconciled one by one afterwards.
        """
        capacity = await self.session.execute(
            select(ResourceCapacity).where(
                ResourceCapacity.facility_id == facility_id,
                ResourceCapacity.resource_type == resource_type,
            )
        )
        capacity_row = capacity.scalar_one_or_none()
        if capacity_row is None:
            return []

        free = (
            capacity_row.staffed_free_count
            if capacity_row.operational_status == OperationalStatus.OPEN
            else 0
        )

        claimed = await self.session.execute(
            select(func.coalesce(func.sum(HoldAllocation.units), 0))
            .join(Hold, HoldAllocation.hold_id == Hold.id)
            .where(
                Hold.facility_id == facility_id,
                HoldAllocation.resource_type == resource_type,
                Hold.state == HoldState.ACTIVE,
                Hold.expires_at > server_time,
            )
        )
        total_claimed = claimed.scalar_one() or 0
        if total_claimed <= free:
            return []

        rows = await self.session.execute(
            select(Hold.incident_id)
            .join(HoldAllocation, HoldAllocation.hold_id == Hold.id)
            .where(
                Hold.facility_id == facility_id,
                HoldAllocation.resource_type == resource_type,
                Hold.state == HoldState.ACTIVE,
                Hold.expires_at > server_time,
            )
            .distinct()
        )
        return [row[0] for row in rows.all()]

    async def flag_incident_holds_at_risk(
        self,
        incident_id: UUID,
        resource_type: str,
        server_time: datetime,
    ) -> list[Hold]:
        """Flag the active holds of one incident for a deficient resource.

        The caller holds the incident lock, so the lock order stays
        incident -> hold -> capacity. A capacity drop never revokes a hold.
        """
        holds = await self.session.execute(
            select(Hold)
            .join(HoldAllocation, HoldAllocation.hold_id == Hold.id)
            .where(
                Hold.incident_id == incident_id,
                HoldAllocation.resource_type == resource_type,
                Hold.state == HoldState.ACTIVE,
                Hold.expires_at > server_time,
            )
            .order_by(Hold.created_at, Hold.id)
            .with_for_update(of=Hold)
        )
        active_holds = list(holds.scalars().unique().all())

        flagged: list[Hold] = []
        for hold in active_holds:
            if not hold.risk_at_risk:
                hold.risk_at_risk = True
                hold.version += 1
                flagged.append(hold)

        if flagged:
            await self.session.flush()

        return flagged

    async def flag_holds_at_risk(
        self,
        facility_id: UUID,
        resource_type: str,
        server_time: datetime,
    ) -> list[Hold]:
        """Flag every active hold of a deficient resource.

        The conservative rule: when the confirmed free count no longer covers
        the outstanding obligations of a resource, every active hold of that
        resource is flagged at risk. No loser is chosen and no hold is
        silently cancelled; the crew/dispatch decide what to do.
        """
        flagged: list[Hold] = []
        for incident_id in await self.get_deficient_incident_ids(
            facility_id, resource_type, server_time
        ):
            flagged.extend(
                await self.flag_incident_holds_at_risk(incident_id, resource_type, server_time)
            )
        return flagged

    # Idempotency
    async def check_idempotency(
        self,
        actor_id: UUID,
        operation: str,
        target_key: str,
        key: str,
        request_hash: str,
    ) -> dict[str, Any] | None:
        """Check idempotency record."""
        from app.models.events import IdempotencyRecord

        result = await self.session.execute(
            select(IdempotencyRecord).where(
                IdempotencyRecord.actor_id == actor_id,
                IdempotencyRecord.operation == operation,
                IdempotencyRecord.target_key == target_key,
                IdempotencyRecord.key == key,
            )
        )
        record = result.scalar_one_or_none()
        if record:
            if record.request_hash == request_hash:
                return record.response
            else:
                from app.core.errors import IdempotencyMismatchError

                raise IdempotencyMismatchError()
        return None

    async def store_idempotency(
        self,
        actor_id: UUID,
        operation: str,
        target_key: str,
        key: str,
        request_hash: str,
        result_code: str,
        response: dict[str, Any],
        expires_at: datetime,
    ) -> None:
        """Store idempotency record."""
        from app.models.events import IdempotencyRecord

        record = IdempotencyRecord(
            actor_id=actor_id,
            operation=operation,
            target_key=target_key,
            key=key,
            request_hash=request_hash,
            result_code=result_code,
            response=response,
            expires_at=expires_at,
        )
        self.session.add(record)
        await self.session.flush()
