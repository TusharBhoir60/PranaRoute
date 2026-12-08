"""Routing repository for fixture-based routes with closure support."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.models.facility import Facility


class RouteRepository:
    """Repository for fixture-based routes with closure support.

    Routes are loaded from data/routes.json. Closure scenarios can make
    routes unavailable during specific time windows.
    """

    def __init__(self, routes_file: str | None = None):
        if routes_file is None:
            # Default to data/routes.json relative to project root
            project_root = Path(__file__).parent.parent.parent.parent
            routes_file = str(project_root / "data" / "routes.json")

        self.routes_file = routes_file
        self._routes_data: dict[str, Any] | None = None
        self._route_index: dict[tuple[str, str], dict] = {}
        self._load_routes()

    def _load_routes(self) -> None:
        """Load routes from JSON file."""
        with Path(self.routes_file).open() as f:
            self._routes_data = json.load(f)

        # Build index for fast lookup: (from_location, to_fixture_key) -> route
        for route in self._routes_data.get("routes", []):
            key = (route["from"], route["to"])
            self._route_index[key] = route

    def get_route(
        self,
        from_location: str,
        to_facility: Facility,
        at_time: datetime | None = None,
    ) -> dict[str, Any] | None:
        """Get route from location to facility.

        Returns None if no route exists or if route is closed at the given time.
        Route unavailability is a normal explicit outcome, not a fabricated ETA.

        Args:
            from_location: Origin location reference (e.g., "Andheri Station, Mumbai")
            to_facility: Destination facility
            at_time: Time to check for closures (defaults to now)

        Returns:
            Route dict with travel_minutes, distance_meters, source, etc. or None
        """
        if at_time is None:
            at_time = datetime.now(timezone.utc)

        key = (from_location, to_facility.fixture_key)
        route = self._route_index.get(key)

        if route is None:
            return None

        # Check if route is available (considering closures)
        if not self._is_route_available(route, at_time):
            return None

        return {
            "travel_minutes": route["travel_minutes"],
            "distance_meters": route["distance_meters"],
            "geometry_ref": route.get("geometry_ref"),
            "source": route["source"],
            "observed_at": route["computed_at"],
            "restriction_version": route["restriction_version"],
            "route_id": route["route_id"],
            "closures": route.get("closures", []),
        }

    def _is_route_available(self, route: dict[str, Any], at_time: datetime) -> bool:
        """Check if route is available at the given time, considering closures."""
        # Base availability flag
        if not route.get("available", True):
            return False

        # Check closure scenarios
        for closure in self._routes_data.get("closure_scenarios", []):
            if route["route_id"] in closure.get("affected_routes", []):
                effective_from = datetime.fromisoformat(
                    closure["effective_from"].replace("Z", "+00:00")
                )
                effective_to = datetime.fromisoformat(
                    closure["effective_to"].replace("Z", "+00:00")
                )
                if effective_from <= at_time <= effective_to:
                    return False

        return True

    def get_all_routes_from(
        self, from_location: str, at_time: datetime | None = None
    ) -> list[dict[str, Any]]:
        """Get all routes from a given location."""
        if at_time is None:
            at_time = datetime.now(timezone.utc)

        routes = []
        for (from_loc, to_fixture), route in self._route_index.items():
            if from_loc == from_location:
                if self._is_route_available(route, at_time):
                    routes.append(
                        {
                            "to_fixture_key": to_fixture,
                            "travel_minutes": route["travel_minutes"],
                            "distance_meters": route["distance_meters"],
                            "source": route["source"],
                            "observed_at": route["computed_at"],
                            "restriction_version": route["restriction_version"],
                            "route_id": route["route_id"],
                        }
                    )
        return routes

    def reload(self) -> None:
        """Reload routes from file (useful for testing)."""
        self._routes_data = None
        self._route_index = {}
        self._load_routes()
