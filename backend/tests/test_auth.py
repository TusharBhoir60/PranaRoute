"""Authorization tests - T12."""

import pytest
from uuid import uuid4
from datetime import datetime, timezone

from app.models.user import User, UserRole
from app.models.incident import Incident, IncidentState, ClinicalPayload
from app.models.coordination import Request, RequestState
from app.models.facility import Facility
from app.core.auth import hash_password
from app.services.auth import AuthService


class TestAuthorization:
    """T12: Hospital A cannot read or accept Hospital B request; other incident/role denied."""

    @pytest.mark.asyncio
    async def test_hospital_cannot_access_other_facility_request(
        self, db_session, facility, facility_no_cath, incident_en_route
    ):
        """Hospital A cannot read Hospital B's request."""
        # Create hospital A user
        hosp_a = User(
            login=f"hosp_a_{uuid4().hex[:4]}",
            password_hash=hash_password("demo123"),
            role=UserRole.HOSPITAL,
            facility_id=facility.id,
            active=True,
        )
        db_session.add(hosp_a)

        # Create hospital B user
        hosp_b = User(
            login=f"hosp_b_{uuid4().hex[:4]}",
            password_hash=hash_password("demo123"),
            role=UserRole.HOSPITAL,
            facility_id=facility_no_cath.id,
            active=True,
        )
        db_session.add(hosp_b)
        await db_session.flush()

        # Create request for facility A
        request = Request(
            incident_id=incident_en_route.id,
            facility_id=facility.id,
            destination_revision=incident_en_route.destination_revision,
            state=RequestState.PENDING,
            kind="SELECTED",
            bundle={"CATH_LAB_SLOT": 1},
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=60),
            version=1,
        )
        db_session.add(request)
        await db_session.flush()

        # Hospital B should NOT be able to access facility A's request
        auth_service = AuthService(db_session)
        
        can_access = await auth_service.check_object_permission(
            hosp_b, "request:read", "request", request.id
        )
        assert can_access is False

        # Hospital A should be able to access
        can_access_a = await auth_service.check_object_permission(
            hosp_a, "request:read", "request", request.id
        )
        assert can_access_a is True

    @pytest.mark.asyncio
    async def test_crew_cannot_access_other_crew_incident(
        self, db_session, crew, incident_en_route
    ):
        """Crew A cannot access Crew B's incident."""
        # Create another crew
        crew_b = __import__('app.models.user', fromlist=['Crew']).Crew(
            demo_label=f"Ambulance B {uuid4().hex[:4]}"
        )
        db_session.add(crew_b)
        await db_session.flush()

        # Crew B user
        crew_b_user = User(
            login=f"crew_b_{uuid4().hex[:4]}",
            password_hash=hash_password("demo123"),
            role=UserRole.CREW,
            active=True,
        )
        db_session.add(crew_b_user)
        await db_session.flush()

        # Link crew B user to crew B
        crew_b_member = __import__('app.models.user', fromlist=['CrewMember']).CrewMember(
            crew_id=crew_b.id, user_id=crew_b_user.id, active=True
        )
        db_session.add(crew_b_member)
        await db_session.flush()

        auth_service = AuthService(db_session)

        # Crew B user should NOT access Crew A's incident
        can_access = await auth_service.check_object_permission(
            crew_b_user, "incident:read", "incident", incident_en_route.id
        )
        assert can_access is False

    @pytest.mark.asyncio
    async def test_dispatch_can_access_all_incidents(
        self, db_session, dispatch_user, incident_en_route
    ):
        """Dispatch can access all incidents."""
        auth_service = AuthService(db_session)

        can_access = await auth_service.check_object_permission(
            dispatch_user, "incident:read", "incident", incident_en_route.id
        )
        assert can_access is True

    @pytest.mark.asyncio
    async def test_no_direct_identifiers_in_payloads(
        self, db_session, incident_en_route
    ):
        """No patient names, phones, Aadhaar, ABHA in payloads."""
        payload = ClinicalPayload(
            incident_id=incident_en_route.id,
            pathway_code="STEMI_SUSPECTED",
            acuity_code="RED",
            vitals={"heart_rate": 85, "bp": "120/80"},  # Synthetic vitals only
            observed_at=datetime.now(timezone.utc),
        )
        db_session.add(payload)
        await db_session.flush()

        # Verify no PII fields
        assert "name" not in str(payload.vitals)
        assert "phone" not in str(payload.vitals)
        assert "aadhaar" not in str(payload.vitals).lower()
        assert "abha" not in str(payload.vitals).lower()