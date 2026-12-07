"""Request, hold, and hold allocation models."""

from datetime import datetime
from enum import Enum as PyEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
)
from sqlalchemy import (
    Enum as SQLEnum,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin, VersionMixin
from app.models.facility import Facility

if TYPE_CHECKING:  # pragma: no cover - typing only
    from app.models.incident import Incident


class RequestState(str, PyEnum):
    PENDING = "PENDING"
    ACCEPTED_HELD = "ACCEPTED_HELD"
    ACCEPTED_OFFER = "ACCEPTED_OFFER"
    REJECTED = "REJECTED"
    TIMED_OUT = "TIMED_OUT"
    CANCELLED = "CANCELLED"
    CAPACITY_CONFLICT = "CAPACITY_CONFLICT"


class RequestKind(str, PyEnum):
    SELECTED = "SELECTED"
    ALTERNATE = "ALTERNATE"


class Request(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """Hospital request for an incident."""

    __tablename__ = "requests"

    incident_id: Mapped[PG_UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    facility_id: Mapped[PG_UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("facilities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    destination_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[RequestState] = mapped_column(
        SQLEnum(RequestState, name="request_state"),
        default=RequestState.PENDING,
        nullable=False,
        index=True,
    )
    kind: Mapped[RequestKind] = mapped_column(
        SQLEnum(RequestKind, name="request_kind"), nullable=False
    )
    bundle: Mapped[dict] = mapped_column(
        JSONB, nullable=False
    )  # Normalized, versioned resource bundle
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    offer_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )  # For ACCEPTED_OFFER
    rank_snapshot_id: Mapped[PG_UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("rank_snapshots.id", ondelete="SET NULL"), nullable=True
    )
    reason_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    response_actor: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Relationships
    incident: Mapped["Incident"] = relationship(back_populates="requests")
    facility: Mapped["Facility"] = relationship(back_populates="requests")
    hold: Mapped["Hold | None"] = relationship(back_populates="request", uselist=False)

    __table_args__ = (
        # At most one PENDING request per incident
        Index(
            "ix_requests_incident_pending_unique",
            "incident_id",
            unique=True,
            postgresql_where="state = 'PENDING'",
        ),
        Index("ix_requests_facility_state_expires", "facility_id", "state", "expires_at"),
    )

    def __repr__(self) -> str:
        return f"<Request(id={self.id}, incident_id={self.incident_id}, facility_id={self.facility_id}, state={self.state})>"


class HoldState(str, PyEnum):
    ACTIVE = "ACTIVE"
    CONSUMED = "CONSUMED"
    RELEASED = "RELEASED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"


class Hold(Base, UUIDMixin, TimestampMixin, VersionMixin):
    """Resource hold for an incident."""

    __tablename__ = "holds"

    incident_id: Mapped[PG_UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    facility_id: Mapped[PG_UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("facilities.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    request_id: Mapped[PG_UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("requests.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    state: Mapped[HoldState] = mapped_column(
        SQLEnum(HoldState, name="hold_state"), default=HoldState.ACTIVE, nullable=False, index=True
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    risk_at_risk: Mapped[bool] = mapped_column(default=False, nullable=False)  # AT_RISK flag
    reconciled_risk: Mapped[bool | None] = mapped_column(nullable=True)

    # Relationships
    incident: Mapped["Incident"] = relationship()
    facility: Mapped["Facility"] = relationship()
    request: Mapped["Request"] = relationship(back_populates="hold")
    allocations: Mapped[list["HoldAllocation"]] = relationship(
        back_populates="hold", cascade="all, delete-orphan"
    )

    __table_args__ = (
        # At most one ACTIVE hold per incident
        Index(
            "ix_holds_incident_active_unique",
            "incident_id",
            unique=True,
            postgresql_where="state = 'ACTIVE'",
        ),
        Index("ix_holds_facility_state_expires", "facility_id", "state", "expires_at"),
    )

    def __repr__(self) -> str:
        return f"<Hold(id={self.id}, incident_id={self.incident_id}, facility_id={self.facility_id}, state={self.state})>"


class HoldAllocation(Base, TimestampMixin):
    """Individual resource allocation within a hold.

    Composite primary key (hold_id, resource_type) per DATABASE_SCHEMA.md.
    """

    __tablename__ = "hold_allocations"

    hold_id: Mapped[PG_UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("holds.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )
    facility_id: Mapped[PG_UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("facilities.id", ondelete="RESTRICT"),
        nullable=False,
    )
    resource_type: Mapped[str] = mapped_column(String(50), primary_key=True, nullable=False)
    units: Mapped[int] = mapped_column(nullable=False)

    # Relationships
    hold: Mapped["Hold"] = relationship(back_populates="allocations")
    # capacity relationship removed - composite FK not supported natively

    __table_args__ = (
        CheckConstraint("units > 0", name="ck_hold_allocation_units_positive"),
        # Composite FK to resource_capacities (facility_id, resource_type):
        # an allocation may only reference a capacity row of its own facility.
        ForeignKeyConstraint(
            ["facility_id", "resource_type"],
            ["resource_capacities.facility_id", "resource_capacities.resource_type"],
            ondelete="RESTRICT",
            name="fk_hold_allocations_capacity",
        ),
    )

    def __repr__(self) -> str:
        return f"<HoldAllocation(hold_id={self.hold_id}, resource={self.resource_type}, units={self.units})>"
