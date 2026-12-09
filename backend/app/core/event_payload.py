"""Allowlisted coordination metadata for timeline and invalidation events."""

from datetime import datetime
from uuid import UUID

REFERENCE_FIELDS = {
    "crew_id",
    "facility_id",
    "hold_id",
    "incident_id",
    "new_facility_id",
    "previous_facility_id",
    "primary_facility_id",
    "rank_snapshot_id",
    "request_id",
}
TIME_FIELDS = {"expires_at", "new_expires_at", "offer_expires_at", "observation_time"}
CODE_FIELDS = {"handover_accounting_status", "kind", "resource_type", "state"}


def minimize_event_payload(payload: dict) -> dict:
    result = {}
    for key, value in payload.items():
        if key in REFERENCE_FIELDS and isinstance(value, str):
            try:
                result[key] = str(UUID(value))
            except ValueError:
                continue
        elif key in TIME_FIELDS and isinstance(value, str):
            try:
                result[key] = datetime.fromisoformat(value.replace("Z", "+00:00")).isoformat()
            except ValueError:
                continue
        elif key in CODE_FIELDS and isinstance(value, str) and len(value) <= 40:
            if value.isascii() and value.replace("_", "").isalnum() and value.isupper():
                result[key] = value
        elif key in {"revision", "offer_conversion", "forced"} and isinstance(value, int):
            result[key] = value
    return result
