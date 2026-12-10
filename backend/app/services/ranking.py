"""Ranking service for hospital selection and ETT calculation."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import get_server_time_utc
from app.core.config import settings
from app.core.errors import (
    InvalidInputError,
    InvalidTransitionError,
    NotFoundError,
    StaleVersionError,
)
from app.models.facility import Facility, StabilizationStatus
from app.models.incident import IncidentState, RankSnapshot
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
        self.route_repo = RouteRepository()

    async def rank_hospitals(
        self, incident_id: UUID, data: RankRequest, *, commit: bool = True
    ) -> RankResponse:
        """Rank confirmed demo inputs against actual synthetic origin and backup routes."""
        incident = await self.incident_repo.lock_incident(incident_id)
        if not incident:
            raise NotFoundError("Incident not found")
        if incident.state_version != data.expected_state_version:
            raise StaleVersionError()
        if incident.state not in (IncidentState.CREATED, IncidentState.EN_ROUTE):
            raise InvalidTransitionError("Cannot rank in current state")
        if not incident.clinical_payload:
            raise InvalidTransitionError("Confirm intake before ranking")
        if data.location_ref != incident.location_ref:
            raise InvalidInputError("Ranking origin must match the confirmed intake")

        pathway_code = incident.clinical_payload.pathway_code
        facilities = await self.facility_repo.list_eligible_for_pathway(
            pathway_code, workspace_id=incident.workspace_id
        )
        server_time = await get_server_time_utc(self.session)

        candidates = []
        excluded = []
        for facility in facilities:
            check = await self._check_capability(facility, pathway_code)
            route = self.route_repo.get_route(incident.location_ref, facility, server_time)
            reasons = check.exclusion_codes
            if not route:
                reasons = [*reasons, "NO_ROUTE"]
            elif (
                data.restriction_version
                and route["restriction_version"] != data.restriction_version
            ):
                reasons = [*reasons, "RESTRICTION_VERSION_UNAVAILABLE"]
            if reasons:
                excluded.append(
                    ExcludedFacility(
                        facility_id=facility.id,
                        facility_name=facility.display_name,
                        exclusion_codes=reasons,
                    )
                )
            else:
                candidates.append((facility, route))

        ranked = []
        door_minutes = 3  # Synthetic fixture policy.
        for facility, route in candidates:
            (
                probability,
                quality,
                observed_at,
                source,
            ) = await self.readiness_repo.calculate_p_arrival(
                facility.id, "CATH_LAB_SLOT", route["travel_minutes"], server_time
            )
            transfer_routes = []
            for backup, _ in candidates:
                if backup.id == facility.id:
                    continue
                transfer = self.route_repo.get_route(facility.fixture_key, backup, server_time)
                if transfer and transfer["restriction_version"] == route["restriction_version"]:
                    transfer_routes.append((transfer["travel_minutes"], str(backup.id)))
            backup_route = min(transfer_routes, default=None)
            success, failure, ett, _ = calculate_ett(
                travel_minutes=route["travel_minutes"],
                door_minutes=door_minutes,
                p_arrival=probability,
                fallback_travel_minutes=backup_route[0] if backup_route else None,
                fallback_door_minutes=door_minutes if backup_route else None,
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
                    route_restriction_version=route["restriction_version"],
                    readiness_observed_at=observed_at,
                    readiness_source=source,
                    data_quality=quality,
                    p_arrival=probability,
                    door_minutes=door_minutes,
                    success_minutes=success,
                    failure_minutes=failure,
                    ett_minutes=ett,
                    fallback_facility_id=backup_route[1] if backup_route else None,
                    status="ALTERNATE",
                    exclusion_codes=[],
                    policy_version=settings.policy_version,
                    ruleset_version=settings.ruleset_version,
                )
            )

        ranked.sort(
            key=lambda row: (
                row.ett_minutes if row.ett_minutes is not None else float("inf"),
                row.travel_minutes,
                str(row.facility_id),
            )
        )
        if ranked:
            ranked[0].status = "PRIMARY"
        for row in ranked[3:]:
            row.status = "ELIGIBLE"

        snapshot = RankSnapshot(
            incident_id=incident_id,
            destination_revision=incident.destination_revision,
            input_version_refs={"incident_state_version": incident.state_version},
            ruleset_version=settings.ruleset_version,
            policy_version=settings.policy_version,
            ranked=[row.model_dump(mode="json") for row in ranked],
            excluded=[row.model_dump(mode="json") for row in excluded],
        )
        self.session.add(snapshot)
        await self.session.flush()
        await self.incident_repo.add_event(
            incident_id=incident_id,
            event_type="ranking.updated",
            state_version=incident.state_version,
            payload={"rank_snapshot_id": str(snapshot.id)},
        )
        if commit:
            await self.session.commit()

        return RankResponse(
            rank_snapshot_id=snapshot.id,
            incident_id=incident_id,
            destination_revision=incident.destination_revision,
            ranked=ranked,
            excluded=excluded,
            computed_at=snapshot.computed_at,
            fallback=None if ranked else "MANUAL_COORDINATION",
        )

    async def _check_capability(self, facility: Facility, pathway_code: str) -> "CapabilityCheck":
        """Check if facility has required capability for pathway."""
        required = ("CATH_LAB",) if pathway_code == "STEMI_SUSPECTED" else ()
        exclusion_codes = []
        if not required:
            exclusion_codes.append("UNSUPPORTED_PATHWAY")
        if facility.stabilization_status != StabilizationStatus.CAPABLE:
            exclusion_codes.append("STABILIZATION_UNVERIFIED")

        for service in required:
            capability = await self.facility_repo.get_capability(facility.id, service)
            if not capability:
                exclusion_codes.append(f"NO_{service}")
            elif "UNKNOWN" in (
                capability.exists_status.value,
                capability.staffed_status.value,
                capability.equipment_status.value,
                capability.operational_status.value,
            ):
                exclusion_codes.append(f"{service}_UNVERIFIED")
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


class CapabilityCheck:
    def __init__(self, eligible: bool, exclusion_codes: list[str]):
        self.eligible = eligible
        self.exclusion_codes = exclusion_codes
