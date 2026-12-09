"""Ranking service for hospital selection and ETT calculation."""

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import get_server_time_utc
from app.core.errors import NotFoundError, StaleVersionError
from app.models.facility import Facility
from app.models.incident import RankSnapshot
from app.models.user import User
from app.repositories.events import EventRepository
from app.repositories.facility import FacilityRepository
from app.repositories.incident import IncidentRepository
from app.repositories.readiness import ReadinessRepository, calculate_ett
from app.repositories.routing import RouteRepository
from app.schemas.ranking import ExcludedFacility, RankedFacility, RankRequest, RankResponse


class RankingService:
    """Ranking and hospital selection service."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.facility_repo = FacilityRepository(session)
        self.incident_repo = IncidentRepository(session)
        self.readiness_repo = ReadinessRepository(session)
        self.event_repo = EventRepository(session)
        self.route_repo = RouteRepository()

    async def rank_hospitals(
        self, incident_id: UUID, data: RankRequest, actor: User
    ) -> RankResponse:
        """Rank eligible hospitals for incident."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")

        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        # Get clinical payload for pathway
        if not incident.clinical_payload:
            raise NotFoundError("Clinical payload not confirmed")

        pathway_code = incident.clinical_payload.pathway_code

        # Get eligible facilities
        stabilization_required = pathway_code in ("STEMI_SUSPECTED", "STROKE_SUSPECTED")
        facilities = await self.facility_repo.list_eligible_for_pathway(
            pathway_code, stabilization_required
        )

        # Get server time for forecast
        server_time = await get_server_time_utc(self.session)

        # Rank each facility
        ranked = []
        excluded = []

        for facility in facilities:
            # Check capability gate
            capability_check = await self._check_capability(facility, pathway_code)
            if not capability_check.eligible:
                excluded.append(
                    ExcludedFacility(
                        facility_id=facility.id,
                        facility_name=facility.display_name,
                        exclusion_codes=capability_check.exclusion_codes,
                    )
                )
                continue

            # Get route (fixture for now)
            route = await self._get_fixture_route(incident.location_ref, facility)
            if not route:
                excluded.append(
                    ExcludedFacility(
                        facility_id=facility.id,
                        facility_name=facility.display_name,
                        exclusion_codes=["NO_ROUTE"],
                    )
                )
                continue

            # Calculate readiness forecast
            resource_type = self._get_required_resource(pathway_code)
            p_arrival, quality, observed_at, source = await self.readiness_repo.calculate_p_arrival(
                facility.id, resource_type, route["travel_minutes"], server_time
            )

            # Calculate ETT
            door_minutes = 3  # Fixed for MVP
            fallback = await self._get_fallback(facility, pathway_code, incident_id)

            success_min, failure_min, ett_min, has_fallback = calculate_ett(
                travel_minutes=route["travel_minutes"],
                door_minutes=door_minutes,
                p_arrival=p_arrival,
                fallback_travel_minutes=fallback["travel_minutes"] if fallback else None,
                fallback_door_minutes=fallback["door_minutes"] if fallback else None,
            )

            ranked.append(
                RankedFacility(
                    facility_id=facility.id,
                    facility_name=facility.display_name,
                    travel_minutes=route["travel_minutes"],
                    travel_distance_meters=route["distance_meters"],
                    route_geometry_ref=route.get("geometry_ref"),
                    route_source=route["source"],
                    route_observed_at=route["observed_at"],
                    data_quality=quality,
                    p_arrival=round(p_arrival, 3),
                    door_minutes=door_minutes,
                    success_minutes=success_min,
                    failure_minutes=failure_min,
                    ett_minutes=ett_min,
                    fallback_facility_id=fallback["facility_id"] if fallback else None,
                    status="PRIMARY" if len(ranked) == 0 else "ALTERNATE",
                    exclusion_codes=[],
                    policy_version="v4",
                    ruleset_version="v4",
                )
            )

        # Sort by ETT (deterministic tie-breaking)
        ranked.sort(
            key=lambda x: (
                x.ett_minutes if x.ett_minutes is not None else float("inf"),
                x.travel_minutes,
                str(x.facility_id),
            )
        )

        # Update statuses
        for i, r in enumerate(ranked):
            if i == 0:
                r.status = "PRIMARY"
            elif i < 3:
                r.status = "ALTERNATE"
            else:
                r.status = "EXCLUDED"

        # Create rank snapshot
        snapshot = RankSnapshot(
            incident_id=incident_id,
            destination_revision=incident.destination_revision,
            input_version_refs={
                "clinical_payload_version": incident.state_version
                if incident.clinical_payload
                else 1,
                "facility_capabilities_version": "latest",
                "readiness_reports_version": "latest",
            },
            ruleset_version="v4",
            policy_version="v4",
            ranked=[r.model_dump(mode="json") for r in ranked[:3]],  # Top 3
            excluded=[e.model_dump(mode="json") for e in excluded],
        )
        self.session.add(snapshot)
        await self.session.flush()

        # Add event
        await self.incident_repo.add_event(
            incident_id=incident_id,
            event_type="ranking.updated",
            state_version=incident.state_version,
            payload={
                "rank_snapshot_id": str(snapshot.id),
                "primary_facility_id": str(ranked[0].facility_id) if ranked else None,
            },
        )

        await self.session.commit()

        return RankResponse(
            rank_snapshot_id=snapshot.id,
            incident_id=incident_id,
            destination_revision=incident.destination_revision,
            ranked=ranked,
            excluded=excluded,
            computed_at=datetime.now(timezone.utc),
        )

    async def _check_capability(self, facility: Facility, pathway_code: str) -> "CapabilityCheck":
        """Check if facility has required capability for pathway."""
        # Simplified capability mapping
        pathway_requirements = {
            "STEMI_SUSPECTED": ["CATH_LAB"],
            "STROKE_SUSPECTED": ["STROKE_UNIT", "CT_SCANNER"],
            "TRAUMA": ["TRAUMA_CENTER", "OR", "ICU"],
        }

        required = pathway_requirements.get(pathway_code, [])
        exclusion_codes = []

        for service in required:
            capability = await self.facility_repo.get_capability(facility.id, service)
            if not capability:
                exclusion_codes.append(f"NO_{service}")
            elif capability.exists_status.value != "EXISTS":
                exclusion_codes.append(f"{service}_NOT_EXISTS")
            elif capability.staffed_status.value != "STAFFED":
                exclusion_codes.append(f"{service}_NOT_STAFFED")
            elif capability.equipment_status.value != "AVAILABLE":
                exclusion_codes.append(f"{service}_EQUIP_UNAVAILABLE")
            elif capability.operational_status.value != "OPEN":
                exclusion_codes.append(f"{service}_CLOSED")

        return CapabilityCheck(
            eligible=len(exclusion_codes) == 0,
            exclusion_codes=exclusion_codes,
        )

    def _get_required_resource(self, pathway_code: str) -> str:
        """Get primary resource type for pathway."""
        mapping = {
            "STEMI_SUSPECTED": "CATH_LAB_SLOT",
            "STROKE_SUSPECTED": "STROKE_BED",
            "TRAUMA": "TRAUMA_BAY",
        }
        return mapping.get(pathway_code, "GENERAL_BED")

    async def _get_fixture_route(
        self, location_ref: str, facility: Facility
    ) -> dict[str, Any] | None:
        """Get fixture route from repository with closure support.

        Route unavailable is a normal explicit ranking outcome, not fabricated ETA.
        Returns None if no route exists or route is closed.
        """
        server_time = await get_server_time_utc(self.session)
        route = self.route_repo.get_route(location_ref, facility, server_time)
        return route

    async def _get_fallback(
        self, facility: Facility, pathway_code: str, incident_id: UUID
    ) -> dict[str, Any] | None:
        """Get fallback facility for failure branch."""
        # Simplified - return next best facility
        # In reality, would re-rank excluding current facility
        return None

    async def get_next_alternate(
        self,
        incident_id: UUID,
        exclude_facility_id: UUID,
        data: RankRequest,
        actor: User,
    ) -> tuple[Facility, dict, RankedFacility] | None:
        """Get the next best alternate facility excluding the given one.

        Returns (facility, route, ranked_facility) or None if no alternate exists.
        """
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            return None

        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()

        if not incident.clinical_payload:
            return None

        pathway_code = incident.clinical_payload.pathway_code

        # Get eligible facilities
        stabilization_required = pathway_code in ("STEMI_SUSPECTED", "STROKE_SUSPECTED")
        facilities = await self.facility_repo.list_eligible_for_pathway(
            pathway_code, stabilization_required
        )

        # Filter out the excluded facility
        facilities = [f for f in facilities if f.id != exclude_facility_id]
        if not facilities:
            return None

        # Get server time for forecast
        server_time = await get_server_time_utc(self.session)

        # Rank each facility
        ranked = []

        for facility in facilities:
            # Check capability gate
            capability_check = await self._check_capability(facility, pathway_code)
            if not capability_check.eligible:
                continue

            # Get route (fixture for now)
            route = await self._get_fixture_route(incident.location_ref, facility)
            if not route:
                continue

            # Calculate readiness forecast
            resource_type = self._get_required_resource(pathway_code)
            p_arrival, quality, observed_at, source = await self.readiness_repo.calculate_p_arrival(
                facility.id, resource_type, route["travel_minutes"], server_time
            )

            # Calculate ETT
            door_minutes = 3  # Fixed for MVP
            fallback = await self._get_fallback(facility, pathway_code, incident_id)

            success_min, failure_min, ett_min, has_fallback = calculate_ett(
                travel_minutes=route["travel_minutes"],
                door_minutes=door_minutes,
                p_arrival=p_arrival,
                fallback_travel_minutes=fallback["travel_minutes"] if fallback else None,
                fallback_door_minutes=fallback["door_minutes"] if fallback else None,
            )

            ranked_facility = RankedFacility(
                facility_id=facility.id,
                facility_name=facility.display_name,
                travel_minutes=route["travel_minutes"],
                travel_distance_meters=route["distance_meters"],
                route_geometry_ref=route.get("geometry_ref"),
                route_source=route["source"],
                route_observed_at=route["observed_at"],
                data_quality=quality,
                p_arrival=round(p_arrival, 3),
                door_minutes=door_minutes,
                success_minutes=success_min,
                failure_minutes=failure_min,
                ett_minutes=ett_min,
                fallback_facility_id=fallback["facility_id"] if fallback else None,
                status="ALTERNATE",
                exclusion_codes=[],
                policy_version="v4",
                ruleset_version="v4",
            )

            ranked.append((facility, route, ranked_facility))

        if not ranked:
            return None

        # Sort by ETT (deterministic tie-breaking)
        ranked.sort(
            key=lambda x: (
                x[2].ett_minutes if x[2].ett_minutes is not None else float("inf"),
                x[2].travel_minutes,
                str(x[2].facility_id),
            )
        )

        return ranked[0]


class CapabilityCheck:
    def __init__(self, eligible: bool, exclusion_codes: list[str]):
        self.eligible = eligible
        self.exclusion_codes = exclusion_codes
