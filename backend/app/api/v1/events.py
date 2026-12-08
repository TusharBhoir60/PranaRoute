"""Events routes and WebSocket notifications."""

from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.guards import require_object_permission
from app.core.auth import get_current_user_id
from app.core.database import get_db
from app.core.errors import ForbiddenError
from app.models.events import IncidentEvent
from app.models.user import User
from app.repositories.base import BaseRepository
from app.schemas.events import EventResponse, EventsListResponse

router = APIRouter(prefix="/incidents", tags=["events"])


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Get current authenticated user."""
    user_id = get_current_user_id(request)
    user_repo = BaseRepository(User, db)
    user = await user_repo.get(user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


def check_permission(user: User, permission: str) -> None:
    """Check if user has permission."""
    from app.core.auth import has_permission

    if not has_permission(user.role.value, permission):
        raise ForbiddenError(f"Permission denied: {permission}")


@router.get("/{incident_id}/events", response_model=EventsListResponse)
async def get_events(
    incident_id: UUID,
    request: Request,
    after: int = Query(0, ge=0, alias="after"),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get events for incident after sequence."""
    check_permission(current_user, "incident:events")
    await require_object_permission(db, current_user, "incident:events", "incident", incident_id)

    result = await db.execute(
        select(IncidentEvent)
        .where(
            IncidentEvent.incident_id == incident_id,
            IncidentEvent.sequence > after,
        )
        .order_by(IncidentEvent.sequence)
        .limit(limit)
    )
    events = result.scalars().all()

    next_seq = after + len(events) if events else None

    return EventsListResponse(
        events=[EventResponse.model_validate(e) for e in events],
        next_sequence=next_seq,
    )


# WebSocket connection manager
class ConnectionManager:
    """Manages WebSocket connections per incident."""

    def __init__(self):
        self.active_connections: dict[UUID, list[WebSocket]] = {}

    async def connect(self, incident_id: UUID, websocket: WebSocket, user: User):
        await websocket.accept()
        if incident_id not in self.active_connections:
            self.active_connections[incident_id] = []
        self.active_connections[incident_id].append(websocket)

    def disconnect(self, incident_id: UUID, websocket: WebSocket):
        if incident_id in self.active_connections:
            if websocket in self.active_connections[incident_id]:
                self.active_connections[incident_id].remove(websocket)
            if not self.active_connections[incident_id]:
                del self.active_connections[incident_id]

    async def broadcast(self, incident_id: UUID, message: dict):
        """Broadcast message to all connections for an incident."""
        if incident_id in self.active_connections:
            disconnected = []
            for connection in self.active_connections[incident_id]:
                try:
                    await connection.send_json(message)
                except Exception:
                    disconnected.append(connection)
            for conn in disconnected:
                self.disconnect(incident_id, conn)


manager = ConnectionManager()


@router.websocket("/ws/{incident_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    incident_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """WebSocket endpoint for real-time incident updates.

    Client must send authentication token as first message:
    {"type": "auth", "token": "access_token"}

    Then receives real-time event notifications.
    """
    # Get user from token
    token = None
    user = None

    try:
        # First message must be auth
        data = await websocket.receive_json()
        if data.get("type") != "auth" or "token" not in data:
            await websocket.close(code=4001, reason="Authentication required")
            return

        token = data["token"]

        # Validate token and get user
        from app.core.auth import get_current_user_id_from_token

        try:
            user_id = get_current_user_id_from_token(token)
        except Exception:
            await websocket.close(code=4001, reason="Invalid token")
            return

        user_repo = BaseRepository(User, db)
        user = await user_repo.get(user_id)
        if not user or not user.active:
            await websocket.close(code=4001, reason="User not found or inactive")
            return

        # Check object permission for this incident
        await require_object_permission(db, user, "incident:events", "incident", incident_id)

        # Connect
        await manager.connect(incident_id, websocket, user)

        # Send connection confirmed
        await websocket.send_json({"type": "connected", "incident_id": str(incident_id)})

        # Keep connection alive - listen for ping/close
        while True:
            try:
                data = await websocket.receive_json()
                if data.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
            except WebSocketDisconnect:
                break
            except Exception:
                break

    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.close(code=4000, reason=str(e))
        except Exception:
            pass
    finally:
        manager.disconnect(incident_id, websocket)


async def publish_event_notification(incident_id: UUID, event: IncidentEvent):
    """Publish event notification to WebSocket connections.

    Called after event is committed to database.
    """
    message = {
        "type": "event",
        "incident_id": str(incident_id),
        "event": {
            "sequence": event.sequence,
            "event_type": event.event_type,
            "state_version": event.state_version,
            "payload": event.payload,
        },
    }
    await manager.broadcast(incident_id, message)
