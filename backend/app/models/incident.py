"""Incident, clinical payload, and rank snapshot models."""

import enum
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, UUIDMixin, TimestampMixin, VersionMixin


class IncidentState(str, enum.Enum):
    CREATED = "CREATED"
    EN_ROUTE = "EN_ROUTE"
    ARRIVED = "ARRIVED"
    HANDED_OVER = "HANDED_OVER"
    CANCELLED = "CANCELLED"


class Incident(Base, UUIDMixin, TimestampMixin, VersionMixin):
    __tablename__ = "incidents"

    crew_id: Mapped[UUID] = mapped_column(
        ForeignKey("crews.id", ondelete="RESTRICT"), nullable=False
    )
    state: Mapped[IncidentState] = mapped_column(
        Enum(IncidentState, name="incident_state", create_constraint=True),
        default=IncidentState.CREATED,
        nullable=False,
    )
    destination_facility_id: Mapped[Optional[UUID]] = mapped_column(
        ForeignKey("facilities.id", ondelete="SET NULL"), nullable=True
    )
    destination_revision: Mapped[int] = mapped_column(default=0, nullable=False)
    state_version: Mapped[int] = mapped_column(default=1, nullable=False)
    fmc_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    location_ref: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    simulated: Mapped[bool] = mapped_column(default=True, nullable=False)
    arrived_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    handed_over_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    last_event_sequence: Mapped[int] = mapped_column(default=0, nullable=False)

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


class ClinicalPayload(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "clinical_payloads"

    incident_id: Mapped[UUID] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), primary_key=True
    )
    pathway_code: Mapped[str] = mapped_column(String(50), nullable=False)
    acuity_code: Mapped[str] = mapped_column(String(50), nullable=False)
    age_band: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    vitals: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    observed_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc), nullable=False
    )
    purge_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)

    # Relationships
    incident: Mapped["Incident"] = relationship("Incident", back_populates="clinical_payload")

    __table_args__ = (
        Index("ix_clinical_payloads_purge_at", "purge_at"),
    )


class RankSnapshot(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "rank_snapshots"

    incident_id: Mapped[UUID] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    destination_revision: Mapped[int] = mapped_column(default=0, nullable=False)
    input_version_refs: Mapped[dict] = mapped_column(JSON, nullable=False)
    ruleset_version: Mapped[str] = mapped_column(String(100), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(100), nullable=False)
    ranked: Mapped[list] = mapped_column(JSON, nullable=False)
    excluded: Mapped[list] = mapped_column(JSON, nullable=False)
    computed_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc), nullable=False
    )

    # Relationships
    incident: Mapped["Incident"] = relationship("Incident", back_populates="rank_snapshots")

    __table_args__ = (
        Index("ix_rank_snapshots_incident", "incident_id"),
    )