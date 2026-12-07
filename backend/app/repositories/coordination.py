from datetime import datetime
"""Coordination repository for requests, holds, and allocations."""

from typing import Optional, List, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, text
from sqlalchemy.orm import selectinload

from app.models.coordination import Request, Hold, HoldAllocation, RequestState, RequestKind, HoldState
from app.models.incident import Incident, IncidentState
from app.models.facility import ResourceCapacity, OperationalStatus
from app.repositories.base import BaseRepository
from app.core.clock import get_server_time_utc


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
        bundle: Dict[str, Any],
        expires_at: datetime,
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
        )
        self.session.add(request)
        await self.session.flush()
        return request

    async def get_request(self, id: UUID) -> Optional[Request]:
        """Get request by ID."""
        result = await self.session.execute(
            select(Request).where(Request.id == id)
        )
        return result.scalar_one_or_none()

    async def lock_request(self, id: UUID) -> Optional[Request]:
        """Lock request for update."""
        result = await self.session.execute(
            select(Request).where(Request.id == id).with_for_update()
        )
        return result.scalar_one_or_none()

    async def get_pending_request_for_incident(self, incident_id: UUID) -> Optional[Request]:
        """Get pending request for incident (locked)."""
        result = await self.session.execute(
            select(Request)
            .where(Request.incident_id == incident_id, Request.state == RequestState.PENDING)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def get_requests_for_facility(
        self, facility_id: UUID, states: Optional[List[RequestState]] = None
    ) -> List[Request]:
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
        reason_code: Optional[str] = None,
        response_actor: Optional[str] = None,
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

    # Hold operations
    async def create_hold(
        self,
        incident_id: UUID,
        facility_id: UUID,
        request_id: UUID,
        expires_at: datetime,
        allocations: List[Dict[str, Any]],
    ) -> Hold:
        """Create hold with allocations."""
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

        # Create allocations
        for alloc in allocations:
            hold_alloc = HoldAllocation(
                hold_id=hold.id,
                facility_id=facility_id,
                resource_type=alloc["resource_type"],
                units=alloc["units"],
            )
            self.session.add(hold_alloc)

        await self.session.flush()
        return hold

    async def get_hold(self, id: UUID) -> Optional[Hold]:
        """Get hold by ID."""
        result = await self.session.execute(
            select(Hold).where(Hold.id == id)
        )
        return result.scalar_one_or_none()

    async def lock_hold(self, id: UUID) -> Optional[Hold]:
        """Lock hold for update."""
        result = await self.session.execute(
            select(Hold).where(Hold.id == id).with_for_update()
        )
        return result.scalar_one_or_none()

    async def get_active_hold_for_incident(self, incident_id: UUID) -> Optional[Hold]:
        """Get active hold for incident (locked)."""
        result = await self.session.execute(
            select(Hold)
            .where(Hold.incident_id == incident_id, Hold.state == HoldState.ACTIVE)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def get_active_holds_for_facility(self, facility_id: UUID) -> List[Hold]:
        """Get active holds for facility."""
        result = await self.session.execute(
            select(Hold)
            .where(Hold.facility_id == facility_id, Hold.state == HoldState.ACTIVE)
        )
        return list(result.scalars().all())

    async def get_hold_with_allocations(self, id: UUID) -> Optional[Hold]:
        """Get hold with allocations loaded."""
        result = await self.session.execute(
            select(Hold)
            .options(selectinload(Hold.allocations))
            .where(Hold.id == id)
        )
        return result.scalar_one_or_none()

    async def update_hold_state(
        self,
        hold: Hold,
        state: HoldState,
        ended_at: Optional[datetime] = None,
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
        self, facility_id: UUID, resource_types: List[str]
    ) -> List[ResourceCapacity]:
        """Lock capacity rows for a bundle in deterministic order."""
        if not resource_types:
            return []

        # Sort for deterministic lock order
        sorted_types = sorted(resource_types)

        conditions = [
            (ResourceCapacity.facility_id == facility_id) & (ResourceCapacity.resource_type == rtype)
            for rtype in sorted_types
        ]

        stmt = select(ResourceCapacity).where(or_(*conditions)).with_for_update()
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
        if not capacity_row:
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
        self, facility_id: UUID, bundle: Dict[str, Any], server_time: datetime
    ) -> bool:
        """Check if all bundle resources are available."""
        for resource_type, units in bundle.items():
            allocatable = await self.calculate_allocatable(facility_id, resource_type, server_time)
            if allocatable < units:
                return False
        return True

    async def allocate_bundle(
        self,
        hold: Hold,
        bundle: Dict[str, Any],
    ) -> List[HoldAllocation]:
        """Allocate bundle resources (decrement capacity, create allocations)."""
        allocations = []
        for resource_type, units in bundle.items():
            # Decrement capacity
            capacity = await self.session.execute(
                select(ResourceCapacity).where(
                    ResourceCapacity.facility_id == hold.facility_id,
                    ResourceCapacity.resource_type == resource_type,
                ).with_for_update()
            )
            capacity_row = capacity.scalar_one()
            capacity_row.staffed_free_count -= units
            capacity_row.version += 1

            # Create allocation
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
        """Release hold capacity (increment capacity, mark hold released)."""
        # Get allocations
        result = await self.session.execute(
            select(HoldAllocation).where(HoldAllocation.hold_id == hold.id)
        )
        allocations = list(result.scalars().all())

        for alloc in allocations:
            # Increment capacity
            capacity = await self.session.execute(
                select(ResourceCapacity).where(
                    ResourceCapacity.facility_id == alloc.facility_id,
                    ResourceCapacity.resource_type == alloc.resource_type,
                ).with_for_update()
            )
            capacity_row = capacity.scalar_one_or_none()
            if capacity_row:
                capacity_row.staffed_free_count += alloc.units
                capacity_row.version += 1

        # Update hold state
        hold.state = HoldState.RELEASED
        hold.ended_at = await get_server_time_utc(self.session)
        hold.version += 1
        await self.session.flush()

    async def consume_hold_capacity(self, hold: Hold) -> None:
        """Consume hold at handover (capacity already decremented at allocation)."""
        hold.state = HoldState.CONSUMED
        hold.ended_at = await get_server_time_utc(self.session)
        hold.version += 1
        await self.session.flush()

    # Idempotency
    async def check_idempotency(
        self,
        actor_id: UUID,
        operation: str,
        target_key: str,
        key: str,
        request_hash: str,
    ) -> Optional[Dict[str, Any]]:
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
        response: Dict[str, Any],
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


# Import datetime at top level
from datetime import datetime, timezone