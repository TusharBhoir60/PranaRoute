"""Synthetic demo diagnostics scoped to administrators."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.guards import require_csrf_protection
from app.core.auth import get_current_user_id
from app.core.config import settings
from app.core.database import get_db
from app.core.errors import ForbiddenError
from app.models.events import Audit, IncidentEvent
from app.models.facility import Facility
from app.models.incident import Incident
from app.models.user import User, UserRole

router = APIRouter(prefix="/simulation", tags=["simulation"])


class DemoScenario(BaseModel):
    id: str
    name: str
    description: str


class EventCount(BaseModel):
    event_type: str
    count: int


class DemoEvidence(BaseModel):
    demo_mode: bool
    facility_count: int
    event_counts: list[EventCount]
    audit_count: int
    scenarios: list[DemoScenario]


SCENARIOS = [
    DemoScenario(
        id="baseline",
        name="Intake to handover",
        description="Start at Andheri Station, Mumbai. Request a ranked hospital, accept as its receiving team, then record arrival and handover.",
    ),
    DemoScenario(
        id="timeout",
        name="Request timeout",
        description="Start at Andheri Station, Mumbai. Leave the first request unanswered for 60 seconds and review the alternate offer with dispatch.",
    ),
    DemoScenario(
        id="capacity",
        name="Competing crews",
        description="Have two crews select Metro Heart Institute with one staffed cath lab slot. Compare the accepted request with the capacity conflict.",
    ),
]


async def require_demo_admin(request: Request, db: AsyncSession = Depends(get_db)) -> None:
    user = await db.get(User, get_current_user_id(request))
    if (
        not user
        or not user.active
        or user.is_public_demo
        or user.workspace_id is not None
        or user.role != UserRole.ADMIN
        or not settings.demo_mode
    ):
        raise ForbiddenError("Administrator access to the synthetic demo is required")


@router.get("/evidence", response_model=DemoEvidence)
async def get_demo_evidence(
    db: AsyncSession = Depends(get_db), _admin: None = Depends(require_demo_admin)
) -> DemoEvidence:
    event_counts = await db.execute(
        select(IncidentEvent.event_type, func.count())
        .join(Incident)
        .where(Incident.simulated.is_(True), Incident.workspace_id.is_(None))
        .group_by(IncidentEvent.event_type)
        .order_by(IncidentEvent.event_type)
    )
    audit_count = (
        await db.scalar(
            select(func.count())
            .select_from(Audit)
            .outerjoin(User, User.id == Audit.actor_id)
            .where((User.id.is_(None)) | (User.is_public_demo.is_(False)))
        )
    ) or 0
    return DemoEvidence(
        demo_mode=True,
        facility_count=(
            await db.scalar(
                select(func.count())
                .select_from(Facility)
                .where(Facility.simulated.is_(True), Facility.workspace_id.is_(None))
            )
        )
        or 0,
        event_counts=[EventCount(event_type=kind, count=count) for kind, count in event_counts],
        audit_count=audit_count,
        scenarios=SCENARIOS,
    )


@router.post("/reset")
@router.post("/run")
async def unavailable_simulation_action(
    _admin: None = Depends(require_demo_admin),
    _csrf: None = Depends(require_csrf_protection),
) -> None:
    raise HTTPException(status_code=501, detail="This demo has no state reset or simulator runner")
