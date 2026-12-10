"""Scoped incident event history and committed WebSocket invalidations."""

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
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.guards import validate_session_user
from app.core.auth import decode_auth_context_from_token, get_current_auth_context
from app.core.config import settings
from app.core.database import async_session_maker, get_db
from app.core.errors import ForbiddenError
from app.models.events import IncidentEvent
from app.models.user import UserRole
from app.repositories.events import EventRepository
from app.schemas.events import EventResponse, EventsListResponse
from app.services.auth import AuthService

router = APIRouter(prefix="/incidents", tags=["events"])
EVENT_ROLES = {UserRole.CREW, UserRole.DISPATCH}


async def can_read_events(
    db: AsyncSession,
    user_id: UUID,
    incident_id: UUID,
    payload: dict | None = None,
) -> bool:
    try:
        user = await validate_session_user(db, user_id, payload)
    except (HTTPException, ForbiddenError):
        return False
    auth = AuthService(db)
    return bool(
        user.role in EVENT_ROLES
        and await auth.check_object_permission(user, "incident:events", "incident", incident_id)
    )


@router.get("/{incident_id}/events", response_model=EventsListResponse)
async def get_events(
    incident_id: UUID,
    request: Request,
    after: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
):
    """Return authorized incident history after the supplied sequence."""
    await db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    user_id, payload = get_current_auth_context(request)
    await validate_session_user(db, user_id, payload)
    if not await can_read_events(db, user_id, incident_id, payload):
        raise ForbiddenError("Permission denied: incident:events")
    events = await EventRepository(db).get_events_after(incident_id, after, limit)
    return EventsListResponse(
        events=[EventResponse.model_validate(event) for event in events],
        next_sequence=events[-1].sequence if events else None,
    )


async def socket_permitted(db: AsyncSession, socket: WebSocket, incident_id: UUID) -> bool:
    token = socket.cookies.get(settings.session_cookie_name)
    if not token:
        return False
    try:
        user_id, payload = decode_auth_context_from_token(token)
    except HTTPException:
        return False
    return await can_read_events(db, user_id, incident_id, payload)


class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[UUID, set[WebSocket]] = {}

    def disconnect(self, incident_id: UUID, socket: WebSocket) -> None:
        sockets = self.active_connections.get(incident_id)
        if sockets is not None:
            sockets.discard(socket)
            if not sockets:
                del self.active_connections[incident_id]

    async def close(self, incident_id: UUID, socket: WebSocket) -> None:
        self.disconnect(incident_id, socket)
        try:
            await socket.close(code=1008)
        except (RuntimeError, WebSocketDisconnect):
            pass

    async def close_session(self, token: str) -> None:
        for incident_id, sockets in tuple(self.active_connections.items()):
            for socket in tuple(sockets):
                if socket.cookies.get(settings.session_cookie_name) == token:
                    await self.close(incident_id, socket)

    async def broadcast(self, incident_id: UUID, message: dict) -> None:
        for socket in tuple(self.active_connections.get(incident_id, ())):
            async with async_session_maker() as db:
                allowed = await socket_permitted(db, socket, incident_id)
            if not allowed:
                await self.close(incident_id, socket)
                continue
            if socket not in self.active_connections.get(incident_id, ()):
                continue
            try:
                await socket.send_json(message)
            except (RuntimeError, WebSocketDisconnect):
                self.disconnect(incident_id, socket)


manager = ConnectionManager()


@router.websocket("/ws/{incident_id}")
async def websocket_endpoint(websocket: WebSocket, incident_id: UUID):
    """Authorize the browser session and origin before accepting an incident subscription."""
    if websocket.headers.get("origin") not in settings.allowed_origins:
        await websocket.close(code=1008)
        return
    async with async_session_maker() as db:
        allowed = await socket_permitted(db, websocket, incident_id)
    if not allowed:
        await websocket.close(code=1008)
        return

    await websocket.accept()
    manager.active_connections.setdefault(incident_id, set()).add(websocket)
    try:
        await websocket.send_json({"type": "connected", "incident_id": str(incident_id)})
        while True:
            if await websocket.receive_text() != "ping":
                await manager.close(incident_id, websocket)
                break
            async with async_session_maker() as db:
                allowed = await socket_permitted(db, websocket, incident_id)
            if not allowed or websocket not in manager.active_connections.get(incident_id, ()):
                await manager.close(incident_id, websocket)
                break
            await websocket.send_json({"type": "pong"})
    except (RuntimeError, WebSocketDisconnect):
        pass
    finally:
        manager.disconnect(incident_id, websocket)


async def publish_event_notification(incident_id: UUID, event: IncidentEvent) -> None:
    """Publish only an invalidation and watermark after the event transaction commits."""
    await manager.broadcast(
        incident_id,
        {"type": "event", "incident_id": str(incident_id), "sequence": event.sequence},
    )
