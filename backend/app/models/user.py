"""User, crew, and crew membership models."""

import enum
from typing import TYPE_CHECKING, Optional
from uuid import UUID

from sqlalchemy import Enum, ForeignKey, String, UniqueConstraint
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
    active: Mapped[bool] = mapped_column(default=True, nullable=False)

    # Relationships
    facility: Mapped[Optional["Facility"]] = relationship(
        "Facility", back_populates="users", foreign_keys=[facility_id]
    )
    crew_memberships: Mapped[list["CrewMember"]] = relationship(
        "CrewMember", back_populates="user", foreign_keys="CrewMember.user_id"
    )

    __table_args__ = (UniqueConstraint("login", name="uq_users_login"),)


class Crew(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "crews"

    demo_label: Mapped[str] = mapped_column(String(100), nullable=False)

    # Relationships
    members: Mapped[list["CrewMember"]] = relationship("CrewMember", back_populates="crew")
    incidents: Mapped[list["Incident"]] = relationship("Incident", back_populates="crew")

    __table_args__ = (UniqueConstraint("demo_label", name="uq_crews_demo_label"),)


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
