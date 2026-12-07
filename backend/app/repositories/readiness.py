"""Readiness repository for forecast and reliability."""

from typing import Optional, List, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload

from app.models.facility import ReadinessReport, ReadinessDisposition, OperationalStatus, ReadinessSource
from app.models.coordination import ResourceCapacity
from app.core.config import settings
from datetime import datetime, timezone
import math


class ReadinessRepository:
    """Repository for readiness forecast and reliability calculations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_latest_report(
        self, facility_id: UUID, resource_type: str
    ) -> Optional[ReadinessReport]:
        """Get latest accepted readiness report."""
        result = await self.session.execute(
            select(ReadinessReport)
            .where(
                ReadinessReport.facility_id == facility_id,
                ReadinessReport.resource_type == resource_type,
                ReadinessReport.disposition == ReadinessDisposition.ACCEPTED,
            )
            .order_by(ReadinessReport.received_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def calculate_p_arrival(
        self,
        facility_id: UUID,
        resource_type: str,
        eta_minutes: int,
        server_time: datetime,
    ) -> tuple[float, str, datetime, str]:
        """
        Calculate forecast readiness at arrival.
        
        Returns: (p_arrival, data_quality, observed_at, source)
        """
        report = await self.get_latest_report(facility_id, resource_type)
        
        if not report:
            # No report - use prior (unknown)
            return 0.5, "UNKNOWN", server_time, "NO_REPORT"

        # Calculate age in minutes
        observed_at = report.observed_at or report.received_at
        age_minutes = (server_time - observed_at).total_seconds() / 60
        
        # Get implied probability from report
        if report.count is not None and report.count > 0:
            # Report implies some readiness
            p0 = min(1.0, max(0.0, report.count / 10.0))  # Simplified
        else:
            # Operational status based
            if report.operational_status == OperationalStatus.OPEN:
                p0 = 0.8
            elif report.operational_status == OperationalStatus.DEGRADED:
                p0 = 0.4
            else:
                p0 = 0.0

        # Historical prior (simplified - in reality would be computed from history)
        pi = 0.5  # Neutral prior
        
        # Reliability weight
        r = settings.readiness_reliability_weight
        
        # Effective p0
        p0_eff = r * p0 + (1 - r) * pi
        
        # Decay
        lambda_decay = settings.readiness_decay_lambda
        total_time = age_minutes + eta_minutes
        p_arrival = pi + (p0_eff - pi) * math.exp(-lambda_decay * total_time)
        
        # Clamp
        p_arrival = max(0.0, min(1.0, p_arrival))
        
        # Determine data quality
        if age_minutes <= settings.readiness_quality_high_minutes:
            quality = "HIGH"
        elif age_minutes > settings.readiness_quality_low_minutes:
            quality = "LOW"
        else:
            quality = "MEDIUM"
            
        # Check for conflicts (simplified)
        recent_reports = await self.session.execute(
            select(ReadinessReport)
            .where(
                ReadinessReport.facility_id == facility_id,
                ReadinessReport.resource_type == resource_type,
                ReadinessReport.disposition == ReadinessDisposition.CONFLICT,
            )
            .limit(1)
        )
        if recent_reports.scalar_one_or_none():
            quality = "LOW"

        return p_arrival, quality, observed_at, report.source.value

    async def get_prior_readiness(
        self, facility_id: UUID, resource_type: str, time_window_minutes: int = 60
    ) -> float:
        """Get historical prior readiness rate (simplified)."""
        # In reality, this would query historical outcomes
        # For MVP, return a neutral prior
        return 0.5


def calculate_ett(
    travel_minutes: int,
    door_minutes: int,
    p_arrival: float,
    fallback_travel_minutes: Optional[int] = None,
    fallback_door_minutes: Optional[int] = None,
    detection_retriage_minutes: int = 10,
) -> tuple[Optional[int], Optional[int], Optional[int], bool]:
    """
    Calculate ETT with success/failure branches.
    
    Returns: (success_minutes, failure_minutes, ett_minutes, has_fallback)
    """
    if travel_minutes < 0 or door_minutes < 0:
        return None, None, None, False

    t_success = travel_minutes + door_minutes
    
    has_fallback = fallback_travel_minutes is not None and fallback_door_minutes is not None
    
    if has_fallback and fallback_travel_minutes >= 0 and fallback_door_minutes >= 0:
        t_failure = (
            travel_minutes 
            + detection_retriage_minutes 
            + fallback_travel_minutes 
            + fallback_door_minutes
        )
        ett = int(p_arrival * t_success + (1 - p_arrival) * t_failure)
        return t_success, t_failure, ett, True
    else:
        # No fallback - unresolved risk
        return t_success, None, None, False