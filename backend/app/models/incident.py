"""Incident, clinical payload, and rank snapshot models."""

import enum
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin, UUIDMixin, VersionMixin

if TYPE_CHECKING:  # pragma: no cover - typing only
    from app.models.coordination import Hold, Request
    from app.models.events import IncidentEvent
    from app.models.facility import Facility
    from app.models.user import Crew


class IncidentState(str, enum.Enum):
    CREATED = "CREATED"
    EN_ROUTE = "EN_ROUTE"
    ARRIVED = "ARRIVED"
    HANDED_OVER = "HANDED_OVER"
    CANCELLED = "CANCELLED"


class HandoverAccountingStatus(str, enum.Enum):
    """Accounting status of a clinical handover.

    A clinical handover is never blocked by accounting; when a valid hold is
    missing, expired or the confirmed free count is insufficient the status is
    UNRECONCILED rather than a faked consumption.
    """

    NOT_APPLICABLE = "NOT_APPLICABLE"
    CONSUMED = "CONSUMED"
    UNRECONCILED = "UNRECONCILED"
    RECONCILED = "RECONCILED"


class Incident(Base, UUIDMixin, TimestampMixin, VersionMixin):
    __tablename__ = "incidents"

    crew_id: Mapped[UUID] = mapped_column(
        ForeignKey("crews.id", ondelete="RESTRICT"), nullable=False
    )
    workspace_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("demo_workspaces.id", ondelete="CASCADE"), nullable=True, index=True
    )
    state: Mapped[IncidentState] = mapped_column(
        Enum(IncidentState, name="incident_state", create_constraint=True),
        default=IncidentState.CREATED,
        nullable=False,
    )
    destination_facility_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("facilities.id", ondelete="SET NULL"), nullable=True
    )
    destination_revision: Mapped[int] = mapped_column(default=0, nullable=False)
    state_version: Mapped[int] = mapped_column(default=1, nullable=False)
    fmc_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    location_ref: Mapped[str] = mapped_column(String(200), nullable=False)
    simulated: Mapped[bool] = mapped_column(default=True, nullable=False)
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    handed_over_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_event_sequence: Mapped[int] = mapped_column(default=0, nullable=False)
    handover_accounting_status: Mapped[HandoverAccountingStatus] = mapped_column(
        Enum(HandoverAccountingStatus, name="handover_accounting_status"),
        default=HandoverAccountingStatus.NOT_APPLICABLE,
        nullable=False,
    )

    # Relationships
    crew: Mapped["Crew"] = relationship("Crew", back_populates="incidents")
    destination_facility: Mapped[Optional["Facility"]] = relationship(
        "Facility", foreign_keys=[destination_facility_id]
    )
    clinical_payload: Mapped[Optional["ClinicalPayload"]] = relationship(
        "ClinicalPayload", back_populates="incident", uselist=False, cascade="all, delete-orphan"
    )
    rank_snapshots: Mapped[list["RankSnapshot"]] = relationship(
        "RankSnapshot", back_populates="incident", cascade="all, delete-orphan"
    )
    requests: Mapped[list["Request"]] = relationship(
        "Request", back_populates="incident", cascade="all, delete-orphan"
    )
    holds: Mapped[list["Hold"]] = relationship(
        "Hold", back_populates="incident", cascade="all, delete-orphan"
    )
    events: Mapped[list["IncidentEvent"]] = relationship(
        "IncidentEvent", back_populates="incident", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("destination_revision >= 0", name="ck_incidents_dest_revision_positive"),
        CheckConstraint("state_version >= 1", name="ck_incidents_state_version_positive"),
        Index("ix_incidents_crew_state", "crew_id", "state"),
        Index("ix_incidents_destination_state", "destination_facility_id", "state"),
    )


class ClinicalPayload(Base, TimestampMixin):
    __tablename__ = "clinical_payloads"

    incident_id: Mapped[UUID] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), primary_key=True
    )
    pathway_code: Mapped[str] = mapped_column(String(50), nullable=False)
    acuity_code: Mapped[str] = mapped_column(String(50), nullable=False)
    age_band: Mapped[str | None] = mapped_column(String(20), nullable=True)
    vitals: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    purge_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    incident: Mapped["Incident"] = relationship("Incident", back_populates="clinical_payload")

    __table_args__ = (Index("ix_clinical_payloads_purge_at", "purge_at"),)


class RankSnapshot(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "rank_snapshots"

    incident_id: Mapped[UUID] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    destination_revision: Mapped[int] = mapped_column(default=0, nullable=False)
    input_version_refs: Mapped[dict] = mapped_column(JSONB, nullable=False)
    ruleset_version: Mapped[str] = mapped_column(String(100), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(100), nullable=False)
    ranked: Mapped[list] = mapped_column(JSONB, nullable=False)
    excluded: Mapped[list] = mapped_column(JSONB, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    # Relationships
    incident: Mapped["Incident"] = relationship("Incident", back_populates="rank_snapshots")

    __table_args__ = (Index("ix_rank_snapshots_incident", "incident_id"),)
