"""Facility, capability, capacity, and readiness models."""

from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum as PyEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:  # pragma: no cover - typing only
    from app.models.coordination import Request
    from app.models.user import User


class StabilizationStatus(str, PyEnum):
    """Facility stabilization capability status."""

    CAPABLE = "CAPABLE"
    NOT_CAPABLE = "NOT_CAPABLE"
    UNKNOWN = "UNKNOWN"


class ServiceExistsStatus(str, PyEnum):
    EXISTS = "EXISTS"
    NOT_EXISTS = "NOT_EXISTS"
    UNKNOWN = "UNKNOWN"


class StaffedStatus(str, PyEnum):
    STAFFED = "STAFFED"
    NOT_STAFFED = "NOT_STAFFED"
    UNKNOWN = "UNKNOWN"


class EquipmentStatus(str, PyEnum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    UNKNOWN = "UNKNOWN"


class OperationalStatus(str, PyEnum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    DEGRADED = "DEGRADED"
    UNKNOWN = "UNKNOWN"


class ReadinessSource(str, PyEnum):
    """Source of readiness report."""

    INCIDENT_ACCEPTANCE = "INCIDENT_ACCEPTANCE"
    STAFF_PULSE = "STAFF_PULSE"
    EXTERNAL_FEED = "EXTERNAL_FEED"
    CREW_OBSERVATION = "CREW_OBSERVATION"
    HISTORICAL_PRIOR = "HISTORICAL_PRIOR"


class ReadinessDisposition(str, PyEnum):
    """Disposition of readiness report."""

    ACCEPTED = "ACCEPTED"
    IGNORED = "IGNORED"
    CONFLICT = "CONFLICT"
    REJECTED = "REJECTED"


class Facility(Base, UUIDMixin, TimestampMixin):
    """Hospital/facility."""

    __tablename__ = "facilities"

    fixture_key: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    lat: Mapped[Decimal] = mapped_column(
        nullable=False,
    )  # latitude, bounded -90 to 90
    lon: Mapped[Decimal] = mapped_column(
        nullable=False,
    )  # longitude, bounded -180 to 180
    stabilization_status: Mapped[StabilizationStatus] = mapped_column(
        Enum(StabilizationStatus, name="stabilization_status"),
        default=StabilizationStatus.UNKNOWN,
        nullable=False,
    )
    simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    registry_id: Mapped[str | None] = mapped_column(String(100), nullable=True)  # ABDM facility ID
    workspace_id: Mapped[PG_UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("demo_workspaces.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    # Relationships
    users: Mapped[list["User"]] = relationship(back_populates="facility")
    capabilities: Mapped[list["Capability"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan"
    )
    resource_capacities: Mapped[list["ResourceCapacity"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan"
    )
    readiness_reports: Mapped[list["ReadinessReport"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan"
    )
    requests: Mapped[list["Request"]] = relationship(back_populates="facility")

    __table_args__ = (
        CheckConstraint("lat >= -90 AND lat <= 90", name="ck_facility_lat"),
        CheckConstraint("lon >= -180 AND lon <= 180", name="ck_facility_lon"),
        Index(
            "uq_facilities_private_fixture_key",
            "fixture_key",
            unique=True,
            postgresql_where=text("workspace_id IS NULL"),
        ),
        Index(
            "uq_facilities_workspace_fixture_key",
            "workspace_id",
            "fixture_key",
            unique=True,
            postgresql_where=text("workspace_id IS NOT NULL"),
        ),
    )

    def __repr__(self) -> str:
        return f"<Facility(id={self.id}, name={self.display_name}, fixture_key={self.fixture_key})>"


class Capability(Base, UUIDMixin, TimestampMixin):
    """Facility service capability."""

    __tablename__ = "capabilities"

    facility_id: Mapped[PG_UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("facilities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    service_code: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # e.g., "CATH_LAB", "STROKE_UNIT"
    exists_status: Mapped[ServiceExistsStatus] = mapped_column(
        Enum(ServiceExistsStatus, name="service_exists_status"),
        default=ServiceExistsStatus.UNKNOWN,
        nullable=False,
    )
    staffed_status: Mapped[StaffedStatus] = mapped_column(
        Enum(StaffedStatus, name="staffed_status"),
        default=StaffedStatus.UNKNOWN,
        nullable=False,
    )
    equipment_status: Mapped[EquipmentStatus] = mapped_column(
        Enum(EquipmentStatus, name="equipment_status"),
        default=EquipmentStatus.UNKNOWN,
        nullable=False,
    )
    operational_status: Mapped[OperationalStatus] = mapped_column(
        Enum(OperationalStatus, name="operational_status"),
        default=OperationalStatus.UNKNOWN,
        nullable=False,
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[ReadinessSource] = mapped_column(
        Enum(ReadinessSource, name="readiness_source"), nullable=False
    )
    version: Mapped[int] = mapped_column(default=1, nullable=False)

    # Relationships
    facility: Mapped["Facility"] = relationship(back_populates="capabilities")

    __table_args__ = (
        UniqueConstraint("facility_id", "service_code", name="uq_facility_service"),
        Index("ix_capabilities_facility_service", "facility_id", "service_code"),
    )

    def __repr__(self) -> str:
        return f"<Capability(facility_id={self.facility_id}, service={self.service_code})>"


class ResourceCapacity(Base, TimestampMixin):
    """Facility resource capacity (staffed free count)."""

    __tablename__ = "resource_capacities"

    facility_id: Mapped[PG_UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("facilities.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )
    resource_type: Mapped[str] = mapped_column(
        String(50), primary_key=True, nullable=False
    )  # e.g., "CATH_LAB_SLOT", "MONITORED_BED"
    staffed_free_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    operational_status: Mapped[OperationalStatus] = mapped_column(
        Enum(OperationalStatus, name="operational_status"),
        default=OperationalStatus.UNKNOWN,
        nullable=False,
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    report_id: Mapped[PG_UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("readiness_reports.id", ondelete="SET NULL"),
        nullable=True,
    )
    version: Mapped[int] = mapped_column(default=1, nullable=False)

    # Relationships
    facility: Mapped["Facility"] = relationship(back_populates="resource_capacities")
    # hold_allocations relationship removed - composite FK not supported natively

    __table_args__ = (
        CheckConstraint("staffed_free_count >= 0", name="ck_resource_capacity_nonneg"),
        Index("ix_resource_capacities_facility_resource", "facility_id", "resource_type"),
    )

    def __repr__(self) -> str:
        return f"<ResourceCapacity(facility_id={self.facility_id}, type={self.resource_type}, free={self.staffed_free_count})>"


class ReadinessReport(Base, UUIDMixin, TimestampMixin):
    """Readiness report from various sources."""

    __tablename__ = "readiness_reports"

    facility_id: Mapped[PG_UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("facilities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    source: Mapped[ReadinessSource] = mapped_column(
        Enum(ReadinessSource, name="readiness_source"), nullable=False
    )
    source_event_id: Mapped[str] = mapped_column(
        String(100), nullable=False
    )  # Unique source identity
    source_version: Mapped[int] = mapped_column(default=1, nullable=False)
    observed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )  # Source observation time
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )  # Server reception time
    reporting_actor: Mapped[str] = mapped_column(String(100), nullable=False)
    count: Mapped[int | None] = mapped_column(Integer, nullable=True)  # Reported count
    operational_status: Mapped[OperationalStatus] = mapped_column(
        Enum(OperationalStatus, name="operational_status"), nullable=False
    )
    simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    disposition: Mapped[ReadinessDisposition] = mapped_column(
        Enum(ReadinessDisposition, name="readiness_disposition"),
        default=ReadinessDisposition.ACCEPTED,
        nullable=False,
    )
    correction_of: Mapped[PG_UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("readiness_reports.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relationships
    facility: Mapped["Facility"] = relationship(back_populates="readiness_reports")

    __table_args__ = (
        UniqueConstraint("source_event_id", name="uq_readiness_source_event"),
        Index(
            "ix_readiness_reports_facility_resource_observed",
            "facility_id",
            "resource_type",
            "observed_at",
        ),
    )

    def __repr__(self) -> str:
        return f"<ReadinessReport(facility_id={self.facility_id}, resource={self.resource_type}, source={self.source})>"
