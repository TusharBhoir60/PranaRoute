"""Event schemas."""

from typing import Optional, List, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime


class EventResponse(BaseModel):
    """Event response."""

    incident_id: UUID
    sequence: int
    event_type: str
    state_version: int
    created_at: datetime
    payload: Dict[str, Any]
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class EventsListResponse(BaseModel):
    """Events list response."""

    events: List[EventResponse]
    next_sequence: Optional[int] = None
    model_config = ConfigDict(extra="forbid")