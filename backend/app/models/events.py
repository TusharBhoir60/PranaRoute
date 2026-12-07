"""Event, outbox, idempotency, and audit models."""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, UUIDMixin, TimestampMixin, VersionMixin


class IncidentEvent(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "incident_events"

    incident_id: Mapped[UUID] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    state_version: Mapped[int] = mapped_column(nullable=False)
    payload: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Relationships
    incident: Mapped["Incident"] = relationship("Incident", back_populates="events")
    outbox_entries: Mapped[list["Outbox"]] = relationship(
        "Outbox", back_populates="event"
    )

    __table_args__ = (
        UniqueConstraint("incident_id", "sequence", name="uq_incident_events_incident_sequence"),
        CheckConstraint("sequence > 0", name="ck_incident_events_sequence_positive"),
        Index("ix_incident_events_incident_sequence", "incident_id", "sequence"),
    )


class Outbox(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "outbox"

    incident_id: Mapped[UUID] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(nullable=False)
    attempts: Mapped[int] = mapped_column(default=0, nullable=False)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    next_attempt_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    event_id: Mapped[Optional[UUID]] = mapped_column(
        ForeignKey("incident_events.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    incident: Mapped["Incident"] = relationship("Incident")
    event: Mapped[Optional["IncidentEvent"]] = relationship("IncidentEvent", back_populates="outbox_entries")

    __table_args__ = (
        UniqueConstraint("incident_id", "sequence", name="uq_outbox_incident_sequence"),
        Index("ix_outbox_next_attempt", "next_attempt_at"),
        Index("ix_outbox_undelivered", "delivered_at", "attempts"),
    )


class IdempotencyRecord(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "idempotency_records"

    actor_id: Mapped[UUID] = mapped_column(nullable=False)
    operation: Mapped[str] = mapped_column(String(100), nullable=False)
    target_key: Mapped[str] = mapped_column(String(200), nullable=False)
    key: Mapped[str] = mapped_column(String(100), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    result_code: Mapped[int] = mapped_column(nullable=False)
    response: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "actor_id", "operation", "target_key", "key",
            name="uq_idempotency_records_actor_op_target_key"
        ),
        CheckConstraint("result_code >= 100 AND result_code < 600", name="ck_idempotency_result_code"),
        Index("ix_idempotency_records_expires", "expires_at"),
    )


class Audit(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "audit"

    actor_id: Mapped[Optional[UUID]] = mapped_column(nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    target_type: Mapped[str] = mapped_column(String(100), nullable=False)
    target_ref: Mapped[str] = mapped_column(String(200), nullable=False)
    reason_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    ruleset_version: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    __table_args__ = (
        Index("ix_audit_actor_created", "actor_id", "created_at"),
        Index("ix_audit_target", "target_type", "target_ref"),
    )