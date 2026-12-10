"""User, crew, crew membership, and public demo workspace models."""

import enum
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin, UUIDMixin, VersionMixin

if TYPE_CHECKING:  # pragma: no cover - typing only
    from app.models.facility import Facility
    from app.models.incident import Incident


class UserRole(str, enum.Enum):
    CREW = "CREW"
    DISPATCH = "DISPATCH"
    HOSPITAL = "HOSPITAL"
    ADMIN = "ADMIN"


class DemoWorkspace(Base, UUIDMixin, TimestampMixin):
    """Isolated ephemeral workspace for self-service public demo participants."""

    __tablename__ = "demo_workspaces"

    join_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    last_active_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    users: Mapped[list["User"]] = relationship("User", back_populates="workspace")
    crews: Mapped[list["Crew"]] = relationship("Crew", back_populates="workspace")


class User(Base, UUIDMixin, TimestampMixin, VersionMixin):
    __tablename__ = "users"

    login: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role", create_constraint=True),
        nullable=False,
    )
    facility_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("facilities.id", ondelete="SET NULL"),
        nullable=True,
    )
    workspace_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("demo_workspaces.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    is_public_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    active: Mapped[bool] = mapped_column(default=True, nullable=False)

    # Relationships
    facility: Mapped[Optional["Facility"]] = relationship(
        "Facility", back_populates="users", foreign_keys=[facility_id]
    )
    workspace: Mapped[Optional["DemoWorkspace"]] = relationship(
        "DemoWorkspace", back_populates="users", foreign_keys=[workspace_id]
    )
    crew_memberships: Mapped[list["CrewMember"]] = relationship(
        "CrewMember", back_populates="user", foreign_keys="CrewMember.user_id"
    )

    __table_args__ = (
        UniqueConstraint("login", name="uq_users_login"),
        CheckConstraint(
            "(NOT is_public_demo AND workspace_id IS NULL) OR role != 'ADMIN'",
            name="ck_users_public_demo_never_admin",
        ),
        CheckConstraint(
            "is_public_demo = (workspace_id IS NOT NULL)",
            name="ck_users_public_demo_workspace_pair",
        ),
    )


class Crew(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "crews"

    demo_label: Mapped[str] = mapped_column(String(100), nullable=False)
    workspace_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("demo_workspaces.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    # Relationships
    workspace: Mapped[Optional["DemoWorkspace"]] = relationship(
        "DemoWorkspace", back_populates="crews", foreign_keys=[workspace_id]
    )
    members: Mapped[list["CrewMember"]] = relationship("CrewMember", back_populates="crew")
    incidents: Mapped[list["Incident"]] = relationship("Incident", back_populates="crew")

    __table_args__ = (
        Index(
            "uq_crews_private_demo_label",
            "demo_label",
            unique=True,
            postgresql_where=text("workspace_id IS NULL"),
        ),
        Index(
            "uq_crews_workspace_demo_label",
            "workspace_id",
            "demo_label",
            unique=True,
            postgresql_where=text("workspace_id IS NOT NULL"),
        ),
    )


class CrewMember(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "crew_members"

    crew_id: Mapped[UUID] = mapped_column(
        ForeignKey("crews.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    active: Mapped[bool] = mapped_column(default=True, nullable=False)

    # Relationships
    crew: Mapped["Crew"] = relationship("Crew", back_populates="members")
    user: Mapped["User"] = relationship("User", back_populates="crew_memberships")

    __table_args__ = (UniqueConstraint("crew_id", "user_id", name="uq_crew_members_crew_user"),)
