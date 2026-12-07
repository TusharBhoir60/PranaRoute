"""Event, outbox, idempotency, and audit models."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:  # pragma: no cover - typing only
    from app.models.incident import Incident


class IncidentEvent(Base, TimestampMixin):
    """Append-only incident event.

    Composite primary key (incident_id, sequence) per DATABASE_SCHEMA.md.
    The sequence counter is allocated under the incident row lock.
    """

    __tablename__ = "incident_events"

    incident_id: Mapped[UUID] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), primary_key=True, nullable=False
    )
    sequence: Mapped[int] = mapped_column(primary_key=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    state_version: Mapped[int] = mapped_column(nullable=False)
    payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # Relationships
    incident: Mapped["Incident"] = relationship(back_populates="events")
    outbox_entries: Mapped[list["Outbox"]] = relationship(
        "Outbox", back_populates="event", viewonly=True
    )

    __table_args__ = (
        CheckConstraint("sequence > 0", name="ck_incident_events_sequence_positive"),
        Index("ix_incident_events_incident_sequence", "incident_id", "sequence"),
    )


class Outbox(Base, UUIDMixin, TimestampMixin):
    """Notification outbox row (delivery only, never a capacity authority)."""

    __tablename__ = "outbox"

    incident_id: Mapped[UUID] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(nullable=False)
    attempts: Mapped[int] = mapped_column(default=0, nullable=False)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    incident: Mapped["Incident"] = relationship("Incident")
    event: Mapped[Optional["IncidentEvent"]] = relationship(
        "IncidentEvent",
        back_populates="outbox_entries",
        primaryjoin=(
            "and_(Outbox.incident_id == IncidentEvent.incident_id, "
            "Outbox.sequence == IncidentEvent.sequence)"
        ),
        viewonly=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["incident_id", "sequence"],
            ["incident_events.incident_id", "incident_events.sequence"],
            ondelete="CASCADE",
            name="fk_outbox_event",
        ),
        UniqueConstraint("incident_id", "sequence", name="uq_outbox_incident_sequence"),
        Index("ix_outbox_next_attempt", "next_attempt_at"),
        Index("ix_outbox_undelivered", "delivered_at", "attempts"),
    )


class IdempotencyRecord(Base, UUIDMixin, TimestampMixin):
    """Scoped idempotency record (minimal response payload only)."""

    __tablename__ = "idempotency_records"

    actor_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    operation: Mapped[str] = mapped_column(String(100), nullable=False)
    target_key: Mapped[str] = mapped_column(String(200), nullable=False)
    key: Mapped[str] = mapped_column(String(100), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    result_code: Mapped[str] = mapped_column(String(50), nullable=False)
    response: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "actor_id",
            "operation",
            "target_key",
            "key",
            name="uq_idempotency_records_actor_op_target_key",
        ),
        Index("ix_idempotency_records_expires", "expires_at"),
    )


class Audit(Base, UUIDMixin, TimestampMixin):
    """Minimized audit trail (no vitals, no direct identifiers)."""

    __tablename__ = "audit"

    actor_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    target_type: Mapped[str] = mapped_column(String(100), nullable=False)
    target_ref: Mapped[str] = mapped_column(String(200), nullable=False)
    reason_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    ruleset_version: Mapped[str | None] = mapped_column(String(100), nullable=True)

    __table_args__ = (
        Index("ix_audit_actor_created", "actor_id", "created_at"),
        Index("ix_audit_target", "target_type", "target_ref"),
    )
