"""Authentication service."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import create_access_token, decode_token, verify_password
from app.core.config import settings
from app.core.errors import UnauthenticatedError
from app.models.user import Crew, CrewMember, DemoWorkspace, User, UserRole
from app.repositories.base import BaseRepository
from app.schemas.auth import LoginRequest, LoginResponse, UserResponse


class AuthService:
    """Authentication and authorization service."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.user_repo = BaseRepository(User, session)
        self.crew_repo = BaseRepository(Crew, session)

    async def login(self, request: LoginRequest) -> LoginResponse:
        """Authenticate private user and create session (never matches ephemeral public accounts)."""
        result = await self.session.execute(
            select(User).where(
                User.login == request.login,
                User.active.is_(True),
                User.is_public_demo.is_(False),
                User.workspace_id.is_(None),
            )
        )
        user = result.scalar_one_or_none()

        if not user or not verify_password(request.password, user.password_hash):
            raise UnauthenticatedError("Invalid credentials")

        # Create token
        token_data = {
            "sub": str(user.id),
            "role": user.role.value,
            "facility_id": str(user.facility_id) if user.facility_id else None,
            "workspace_id": None,
            "public_demo": False,
        }
        access_token = create_access_token(token_data)

        return LoginResponse(
            access_token=access_token,
            expires_in=settings.session_max_age_seconds,
            user=await self.user_response(user),
        )

    async def user_response(self, user: User) -> UserResponse:
        response = UserResponse.model_validate(user)
        if user.role == UserRole.CREW:
            crew = await self.session.scalar(
                select(Crew)
                .join(CrewMember)
                .where(CrewMember.user_id == user.id, CrewMember.active.is_(True))
                .order_by(Crew.id)
                .limit(1)
            )
            if crew is not None:
                response.crew_id = crew.id
                response.crew_label = crew.demo_label
        if user.is_public_demo and user.workspace_id is not None:
            workspace = await self.session.get(DemoWorkspace, user.workspace_id)
            if workspace is not None:
                response.workspace_code = workspace.join_code
                response.workspace_expires_at = workspace.expires_at
        return response

    async def validate_token(self, token: str) -> UUID | None:
        """Validate token and return user ID."""
        payload = decode_token(token)
        if not payload:
            return None
        return UUID(payload["sub"])

    async def get_user(self, user_id: UUID) -> User | None:
        """Get user by ID."""
        return await self.user_repo.get(user_id)

    async def get_user_with_crew(self, user_id: UUID) -> User | None:
        """Get user with crew membership."""
        result = await self.session.execute(
            select(User)
            .options(selectinload(User.crew_memberships).selectinload(CrewMember.crew))
            .where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def check_permission(self, user: User, permission: str) -> bool:
        """Check if user has permission (role-based)."""
        from app.core.auth import has_permission

        return has_permission(user.role.value, permission)

    async def check_object_permission(
        self, user: User, permission: str, target_type: str, target_id: UUID
    ) -> bool:
        """Check object-level permission within the user's tenant/workspace boundary."""
        if not user.active or not await self.check_permission(user, permission):
            return False
        if (user.is_public_demo or user.workspace_id is not None) and (
            user.role == UserRole.ADMIN or permission.startswith("admin:")
        ):
            return False

        # Object-level checks
        if target_type == "incident":
            return await self._check_incident_permission(user, target_id)
        elif target_type == "facility":
            return await self._check_facility_permission(user, target_id)
        elif target_type == "request":
            return await self._check_request_permission(user, target_id)
        elif target_type == "hold":
            return await self._check_hold_permission(user, target_id)

        return False

    async def _check_incident_permission(self, user: User, incident_id: UUID) -> bool:
        """Check incident permission."""
        from app.models.incident import Incident

        result = await self.session.execute(
            select(Incident).where(Incident.id == incident_id, Incident.simulated.is_(True))
        )
        incident = result.scalar_one_or_none()
        if not incident or incident.workspace_id != user.workspace_id:
            return False

        # Crew can access their own incidents
        if user.role == UserRole.CREW:
            result = await self.session.execute(
                select(CrewMember).where(
                    CrewMember.crew_id == incident.crew_id,
                    CrewMember.user_id == user.id,
                    CrewMember.active.is_(True),
                )
            )
            return result.scalar_one_or_none() is not None

        # Dispatch can access incidents within the same workspace only
        if user.role == UserRole.DISPATCH:
            return True

        # Alternate facilities receive request metadata through their queue.
        if user.role == UserRole.HOSPITAL:
            return (
                user.facility_id is not None
                and incident.destination_facility_id == user.facility_id
            )

        return False

    async def _check_facility_permission(self, user: User, facility_id: UUID) -> bool:
        """Check facility permission within the same workspace boundary."""
        from app.models.facility import Facility

        facility = await self.session.get(Facility, facility_id)
        if not facility or not facility.simulated or facility.workspace_id != user.workspace_id:
            return False

        if user.role == UserRole.HOSPITAL:
            return user.facility_id == facility_id
        return user.role in (UserRole.CREW, UserRole.DISPATCH, UserRole.ADMIN)

    async def _check_request_permission(self, user: User, request_id: UUID) -> bool:
        """Check request permission within the same workspace boundary."""
        from app.models.coordination import Request
        from app.models.incident import Incident

        result = await self.session.execute(select(Request).where(Request.id == request_id))
        request = result.scalar_one_or_none()
        if not request:
            return False
        incident = await self.session.get(Incident, request.incident_id)
        if not incident or incident.workspace_id != user.workspace_id:
            return False

        # Hospital can only access requests for their facility
        if user.role == UserRole.HOSPITAL:
            return user.facility_id == request.facility_id

        # Crew/dispatch can access requests for their incidents
        if user.role in (UserRole.CREW, UserRole.DISPATCH):
            return await self._check_incident_permission(user, request.incident_id)

        return False

    async def _check_hold_permission(self, user: User, hold_id: UUID) -> bool:
        """Check hold permission within the same workspace boundary."""
        from app.models.coordination import Hold
        from app.models.incident import Incident

        result = await self.session.execute(select(Hold).where(Hold.id == hold_id))
        hold = result.scalar_one_or_none()
        if not hold:
            return False
        incident = await self.session.get(Incident, hold.incident_id)
        if not incident or incident.workspace_id != user.workspace_id:
            return False

        # Hospital can only touch holds at their facility
        if user.role == UserRole.HOSPITAL:
            return user.facility_id == hold.facility_id

        # Crew/dispatch can touch holds of their incidents
        if user.role in (UserRole.CREW, UserRole.DISPATCH):
            return await self._check_incident_permission(user, hold.incident_id)

        return False
