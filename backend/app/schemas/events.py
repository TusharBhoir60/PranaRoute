"""Event schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class EventResponse(BaseModel):
    """Event response."""

    incident_id: UUID
    sequence: int
    event_type: str
    state_version: int
    created_at: datetime
    payload: dict[str, Any]
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class EventsListResponse(BaseModel):
    """Events list response."""

    events: list[EventResponse]
    next_sequence: int | None = None
    model_config = ConfigDict(extra="forbid")
