"""Incident routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.guards import (
    get_current_mutation_user,
    get_current_user,
    require_csrf_protection,
    require_object_permission,
)
from app.core.clock import get_server_time_utc
from app.core.database import get_db
from app.core.errors import ForbiddenError
from app.models.coordination import Hold, HoldState, RequestKind, RequestState
from app.models.coordination import Request as HospitalRequest
from app.models.events import IncidentEvent
from app.models.incident import ClinicalPayload, Incident, IncidentState, RankSnapshot
from app.models.user import Crew, CrewMember, User, UserRole
from app.schemas.events import EventResponse
from app.schemas.hold import HoldResponse
from app.schemas.incident import (
    CrewSummary,
    IncidentArriveRequest,
    IncidentCancelRequest,
    IncidentCreate,
    IncidentDestinationRequest,
    IncidentDiversionRequest,
    IncidentEnRouteRequest,
    IncidentHandoverRequest,
    IncidentIntakeRequest,
    IncidentPreAlertResponse,
    IncidentResponse,
    IncidentSnapshotResponse,
    IncidentVitalsRequest,
)
from app.schemas.ranking import RankResponse
from app.schemas.request import RequestResponse
from app.services.incident import IncidentService

router = APIRouter(prefix="/incidents", tags=["incidents"])


def check_permission(user: User, permission: str) -> None:
    """Check if user has permission."""
    from app.core.auth import has_permission

    if not has_permission(user.role.value, permission):
        raise ForbiddenError(f"Permission denied: {permission}")


@router.post("", response_model=IncidentResponse, status_code=status.HTTP_201_CREATED)
async def create_incident(
    data: IncidentCreate,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_mutation_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Create a new incident."""
    if current_user.role not in (UserRole.CREW, UserRole.DISPATCH):
        raise ForbiddenError("Only crew or dispatch creates incidents")
    check_permission(current_user, "incident:create")

    # Verify crew membership for crew users
    if current_user.role == UserRole.CREW:
        result = await db.execute(
            select(CrewMember).where(
                CrewMember.crew_id == data.crew_id,
                CrewMember.user_id == current_user.id,
                CrewMember.active.is_(True),
            )
        )
        if not result.scalar_one_or_none():
            raise ForbiddenError("Not a member of this crew")

    service = IncidentService(db)
    incident = await service.create_incident(data, current_user, idempotency_key)
    return IncidentResponse.model_validate(incident)


@router.get("", response_model=list[IncidentResponse])
async def list_incidents(
    request: Request,
    state: IncidentState | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List incidents (scoped to user's role and workspace)."""
    check_permission(current_user, "incident:read")
    workspace_filter = (
        Incident.workspace_id.is_(None)
        if current_user.workspace_id is None
        else Incident.workspace_id == current_user.workspace_id
    )
    query = select(Incident).where(Incident.simulated.is_(True), workspace_filter)
    if current_user.role == UserRole.CREW:
        query = query.where(
            Incident.crew_id.in_(
                select(CrewMember.crew_id).where(
                    CrewMember.user_id == current_user.id, CrewMember.active.is_(True)
                )
            )
        )
    elif current_user.role == UserRole.HOSPITAL and current_user.facility_id:
        query = query.where(Incident.destination_facility_id == current_user.facility_id)
    elif current_user.role != UserRole.DISPATCH:
        return []
    if state:
        query = query.where(Incident.state == state)
    incidents = await db.scalars(query.order_by(Incident.created_at.desc()).limit(100))
    return [IncidentResponse.model_validate(incident) for incident in incidents]


@router.get("/crews", response_model=list[CrewSummary])
async def list_crews(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List synthetic demo crews for authorized crew or dispatch assignment."""
    if current_user.role not in (UserRole.CREW, UserRole.DISPATCH):
        raise ForbiddenError("Only crew or dispatch lists demo crews")
    check_permission(current_user, "incident:read")
    workspace_filter = (
        Crew.workspace_id.is_(None)
        if current_user.workspace_id is None
        else Crew.workspace_id == current_user.workspace_id
    )
    query = select(Crew).where(workspace_filter)
    if current_user.role == UserRole.CREW:
        query = query.where(
            Crew.id.in_(
                select(CrewMember.crew_id).where(
                    CrewMember.user_id == current_user.id, CrewMember.active.is_(True)
                )
            )
        )
    crews = await db.scalars(query.order_by(Crew.demo_label))
    return [CrewSummary.model_validate(crew) for crew in crews]


@router.get("/{incident_id}", response_model=IncidentResponse)
async def get_incident(
    incident_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get incident details."""
    service = IncidentService(db)
    incident = await service.get_incident(incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    # Check object permission
    await require_object_permission(db, current_user, "incident:read", "incident", incident_id)

    return IncidentResponse.model_validate(incident)


@router.get("/{incident_id}/snapshot", response_model=IncidentSnapshotResponse)
async def get_snapshot(
    incident_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Read the current state and event watermark from one PostgreSQL snapshot."""
    await db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    current_user = await get_current_user(request, db)
    if current_user.role not in (UserRole.CREW, UserRole.DISPATCH, UserRole.HOSPITAL):
        raise ForbiddenError("Incident snapshots require an operational role")
    await require_object_permission(db, current_user, "incident:read", "incident", incident_id)
    incident = await db.get(Incident, incident_id)
    snapshot_at = await get_server_time_utc(db)

    current_hold = await db.scalar(
        select(Hold).where(
            Hold.incident_id == incident_id,
            Hold.facility_id == incident.destination_facility_id,
            Hold.state == HoldState.ACTIVE,
            Hold.expires_at > snapshot_at,
        )
    )

    request_query = select(HospitalRequest).where(HospitalRequest.incident_id == incident_id)
    is_receiver = current_user.role == UserRole.HOSPITAL
    if is_receiver:
        request_query = request_query.where(
            HospitalRequest.facility_id == current_user.facility_id,
            HospitalRequest.destination_revision == incident.destination_revision,
        )
    requests = (
        await db.scalars(
            request_query.order_by(HospitalRequest.created_at.desc(), HospitalRequest.id)
        )
    ).all()

    events = []
    latest_rank = None
    if not is_receiver:
        recent = (
            await db.scalars(
                select(IncidentEvent)
                .where(IncidentEvent.incident_id == incident_id)
                .order_by(IncidentEvent.sequence.desc())
                .limit(500)
            )
        ).all()
        events = [EventResponse.model_validate(event) for event in reversed(recent)]

        rank = await db.scalar(
            select(RankSnapshot)
            .where(RankSnapshot.incident_id == incident_id)
            .order_by(RankSnapshot.computed_at.desc(), RankSnapshot.id)
            .limit(1)
        )
        if rank is not None:
            latest_rank = RankResponse(
                rank_snapshot_id=rank.id,
                incident_id=incident_id,
                destination_revision=rank.destination_revision,
                ranked=rank.ranked,
                excluded=rank.excluded,
                computed_at=rank.computed_at,
                fallback=None if rank.ranked else "MANUAL_COORDINATION",
            )

    latest_event = events[-1].sequence if events else 0
    return IncidentSnapshotResponse(
        incident=IncidentResponse.model_validate(incident),
        events=events,
        active_hold=HoldResponse.model_validate(current_hold) if current_hold else None,
        requests=[RequestResponse.model_validate(row) for row in requests],
        latest_rank=latest_rank,
        next_sequence=max(incident.last_event_sequence, latest_event) + 1,
        snapshot_at=snapshot_at,
    )


@router.post("/{incident_id}/intake", response_model=IncidentResponse)
async def confirm_intake(
    incident_id: UUID,
    data: IncidentIntakeRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_mutation_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Confirm clinician-entered intake."""
    if current_user.role != UserRole.CREW:
        raise ForbiddenError("Only the assigned crew confirms intake")
    check_permission(current_user, "incident:update")
    await require_object_permission(db, current_user, "incident:update", "incident", incident_id)

    service = IncidentService(db)
    incident = await service.confirm_intake(incident_id, data, current_user, idempotency_key)
    return IncidentResponse.model_validate(incident)


@router.post("/{incident_id}/en-route", response_model=IncidentResponse)
async def mark_en_route(
    incident_id: UUID,
    data: IncidentEnRouteRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_mutation_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Mark incident as en route."""
    if current_user.role != UserRole.CREW:
        raise ForbiddenError("Only the assigned crew controls transport")
    check_permission(current_user, "incident:update")
    await require_object_permission(db, current_user, "incident:update", "incident", incident_id)

    service = IncidentService(db)
    incident = await service.mark_en_route(incident_id, data, current_user, idempotency_key)
    return IncidentResponse.model_validate(incident)


@router.post("/{incident_id}/destination", response_model=IncidentResponse)
async def confirm_destination(
    incident_id: UUID,
    data: IncidentDestinationRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_mutation_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Confirm destination (selected or alternate offer conversion)."""
    if current_user.role != UserRole.CREW:
        raise ForbiddenError("Only the assigned crew confirms destinations")
    check_permission(current_user, "incident:destination")
    await require_object_permission(
        db, current_user, "incident:destination", "incident", incident_id
    )

    service = IncidentService(db)
    incident = await service.confirm_destination(incident_id, data, current_user, idempotency_key)
    return IncidentResponse.model_validate(incident)


@router.post("/{incident_id}/diversion", response_model=IncidentResponse)
async def divert(
    incident_id: UUID,
    data: IncidentDiversionRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_mutation_user),
    _csrf: None = Depends(require_csrf_protection),
):
    if current_user.role != UserRole.CREW:
        raise ForbiddenError("Only the assigned crew can divert")
    await require_object_permission(db, current_user, "incident:diversion", "incident", incident_id)
    incident = await IncidentService(db).divert(incident_id, data, current_user, idempotency_key)
    return IncidentResponse.model_validate(incident)


@router.get("/{incident_id}/pre-alert", response_model=IncidentPreAlertResponse)
async def get_pre_alert(
    incident_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != UserRole.HOSPITAL or not current_user.facility_id:
        raise ForbiddenError("Receiving hospital access required")
    server_time = await get_server_time_utc(db)
    workspace_filter = (
        Incident.workspace_id.is_(None)
        if current_user.workspace_id is None
        else Incident.workspace_id == current_user.workspace_id
    )
    query = (
        select(ClinicalPayload)
        .join(Incident, Incident.id == ClinicalPayload.incident_id)
        .join(HospitalRequest, HospitalRequest.incident_id == Incident.id)
        .where(
            Incident.id == incident_id,
            workspace_filter,
            Incident.destination_facility_id == current_user.facility_id,
            Incident.state.in_(
                (IncidentState.CREATED, IncidentState.EN_ROUTE, IncidentState.ARRIVED)
            ),
            HospitalRequest.facility_id == current_user.facility_id,
            HospitalRequest.destination_revision == Incident.destination_revision,
            HospitalRequest.kind == RequestKind.SELECTED,
            (
                (HospitalRequest.state == RequestState.PENDING)
                & (HospitalRequest.expires_at > server_time)
            )
            | select(Hold.id)
            .where(
                Hold.request_id == HospitalRequest.id,
                Hold.state == HoldState.ACTIVE,
                Hold.expires_at > server_time,
            )
            .exists(),
        )
        .limit(1)
    )
    payload = await db.scalar(query)
    if not payload:
        raise ForbiddenError("Active receiving coordination required")
    allowed_vitals = {
        key: value
        for key, value in (payload.vitals or {}).items()
        if key in ("heart_rate", "spo2", "systolic_bp", "diastolic_bp")
    }
    return IncidentPreAlertResponse(
        incident_id=incident_id,
        pathway_code=payload.pathway_code,
        acuity_code=payload.acuity_code,
        observed_at=payload.observed_at,
        vitals=allowed_vitals or None,
    )


@router.post("/{incident_id}/vitals", response_model=IncidentResponse)
async def submit_vitals(
    incident_id: UUID,
    data: IncidentVitalsRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_mutation_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Submit vitals sample."""
    if current_user.role != UserRole.CREW:
        raise ForbiddenError("Only the assigned crew records vitals")
    check_permission(current_user, "incident:vitals")
    await require_object_permission(db, current_user, "incident:vitals", "incident", incident_id)

    service = IncidentService(db)
    incident = await service.submit_vitals(incident_id, data, current_user)
    return IncidentResponse.model_validate(incident)


@router.post("/{incident_id}/arrive", response_model=IncidentResponse)
async def mark_arrived(
    incident_id: UUID,
    data: IncidentArriveRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_mutation_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Mark incident as arrived."""
    if current_user.role != UserRole.CREW:
        raise ForbiddenError("Only the assigned crew confirms arrival")
    check_permission(current_user, "incident:arrive")
    await require_object_permission(db, current_user, "incident:arrive", "incident", incident_id)

    service = IncidentService(db)
    incident = await service.mark_arrived(incident_id, data, current_user, idempotency_key)
    return IncidentResponse.model_validate(incident)


@router.post("/{incident_id}/handover", response_model=IncidentResponse)
async def handover(
    incident_id: UUID,
    data: IncidentHandoverRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_mutation_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Hospital handover acknowledgement."""
    if current_user.role != UserRole.HOSPITAL:
        raise ForbiddenError("Only the receiving hospital performs handover")
    check_permission(current_user, "incident:handover")
    await require_object_permission(db, current_user, "incident:handover", "incident", incident_id)

    service = IncidentService(db)
    incident = await service.handover(incident_id, data, current_user, idempotency_key)
    return IncidentResponse.model_validate(incident)


@router.post("/{incident_id}/cancel", response_model=IncidentResponse)
async def cancel_incident(
    incident_id: UUID,
    data: IncidentCancelRequest,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_mutation_user),
    _csrf: None = Depends(require_csrf_protection),
):
    """Cancel incident."""
    check_permission(current_user, "incident:cancel")
    await require_object_permission(db, current_user, "incident:cancel", "incident", incident_id)

    service = IncidentService(db)
    incident = await service.cancel(incident_id, data, current_user, idempotency_key)
    return IncidentResponse.model_validate(incident)
