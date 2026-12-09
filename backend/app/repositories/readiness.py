"""Readiness repository for forecast and reliability.

Implements the documented forecast (docs/02-design/ALGORITHM_DESIGN.md):

    p0_eff      = r*p0 + (1-r)*pi
    p_arrival   = pi + (p0_eff-pi)*exp(-lambda*(age+ETA))

`pi` is the historical prior, `p0` the report-implied readiness, `r` the
reporting reliability weight and `lambda` the per-minute decay constant.
Forecasts are synthetic demonstrations: a forecast is never an
acknowledgement, a confirmed count, or a clinical claim.
"""

import math
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.facility import (
    OperationalStatus,
    ReadinessDisposition,
    ReadinessReport,
)


class ReadinessRepository:
    """Repository for readiness forecast and reliability calculations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_latest_report(self, facility_id, resource_type: str) -> ReadinessReport | None:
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
        facility_id,
        resource_type: str,
        eta_minutes: int,
        server_time: datetime,
    ) -> tuple[float, str, datetime | None, str]:
        """Calculate forecast readiness at arrival.

        Returns: (p_arrival, data_quality, observed_at, source)
        """
        prior = settings.readiness_prior_default

        if eta_minutes is None or not math.isfinite(eta_minutes) or eta_minutes < 0:
            # Invalid ETA -> prior only, quality unknown (no fabricated score).
            return prior, "UNKNOWN", None, "NO_REPORT"

        report = await self.get_latest_report(facility_id, resource_type)

        if not report:
            # No report - prior only, explicitly unknown quality.
            return prior, "UNKNOWN", None, "NO_REPORT"

        # Use source observation time (not receive time).
        observed_at = report.observed_at
        source = report.source.value

        if observed_at is None:
            return prior, "UNKNOWN", None, source

        if observed_at.tzinfo is None:
            observed_at = observed_at.replace(tzinfo=server_time.tzinfo)

        age_minutes = (server_time - observed_at).total_seconds() / 60

        if age_minutes < 0:
            # Implausible future observation -> reject, prior only.
            return prior, "UNKNOWN", observed_at, source

        # Report-implied readiness p0 (synthetic demo defaults).
        if report.operational_status == OperationalStatus.OPEN and (
            report.count is None or report.count > 0
        ):
            p0 = settings.readiness_prior_open
        elif report.operational_status == OperationalStatus.DEGRADED:
            p0 = settings.readiness_prior_degraded
        else:
            p0 = settings.readiness_prior_full

        # Reliability weight r and decay lambda.
        r = settings.readiness_reliability_weight
        lambda_decay = settings.readiness_decay_lambda

        if not math.isfinite(lambda_decay) or lambda_decay < 0:
            return prior, "UNKNOWN", observed_at, source

        p0_eff = r * p0 + (1 - r) * prior

        total_time = age_minutes + eta_minutes
        p_arrival = prior + (p0_eff - prior) * math.exp(-lambda_decay * total_time)

        if not math.isfinite(p_arrival):
            return prior, "UNKNOWN", observed_at, source

        p_arrival = max(0.0, min(1.0, p_arrival))

        # Data quality from observation age.
        if age_minutes <= settings.readiness_quality_high_minutes:
            quality = "HIGH"
        elif age_minutes > settings.readiness_quality_low_minutes:
            quality = "LOW"
        else:
            quality = "MEDIUM"

        # A conflicting report degrades confidence.
        conflict = await self.session.execute(
            select(ReadinessReport)
            .where(
                ReadinessReport.facility_id == facility_id,
                ReadinessReport.resource_type == resource_type,
                ReadinessReport.disposition == ReadinessDisposition.CONFLICT,
                ReadinessReport.received_at >= report.received_at,
            )
            .limit(1)
        )
        if conflict.scalar_one_or_none():
            return prior, "UNKNOWN", observed_at, source

        return p_arrival, quality, observed_at, source

    async def get_prior_readiness(
        self, facility_id, resource_type: str, time_window_minutes: int = 60
    ) -> float:
        """Get historical prior readiness rate (demo: neutral prior)."""
        return settings.readiness_prior_default


def calculate_ett(
    travel_minutes: int,
    door_minutes: int,
    p_arrival: float,
    fallback_travel_minutes: int | None = None,
    fallback_door_minutes: int | None = None,
    detection_retriage_minutes: int = 10,
) -> tuple[int | None, int | None, float | None, bool]:
    """Calculate ETT with success/failure branches.

    T_success = travel + door
    T_failure = travel + detection_retriage + fallback_travel + fallback_door
    ETT       = p*T_success + (1-p)*T_failure

    Without a resolved backup there is no finite ETT (unresolved risk).
    Returns: (success_minutes, failure_minutes, ett_minutes, has_fallback)
    """
    if travel_minutes is None or door_minutes is None:
        return None, None, None, False
    if not all(math.isfinite(value) and value >= 0 for value in (travel_minutes, door_minutes)):
        return None, None, None, False

    # Clamp finite probability inputs into [0,1]; reject NaN/Infinity.
    if p_arrival is None or not math.isfinite(p_arrival):
        p = None
    else:
        p = max(0.0, min(1.0, float(p_arrival)))

    t_success = travel_minutes + door_minutes

    has_fallback = (
        fallback_travel_minutes is not None
        and fallback_door_minutes is not None
        and all(
            math.isfinite(value) and value >= 0
            for value in (
                fallback_travel_minutes,
                fallback_door_minutes,
                detection_retriage_minutes,
            )
        )
    )

    if has_fallback:
        t_failure = (
            travel_minutes
            + detection_retriage_minutes
            + fallback_travel_minutes
            + fallback_door_minutes
        )
        ett = p * t_success + (1 - p) * t_failure if p is not None else None
        return t_success, t_failure, ett, True

    # No fallback - unresolved risk, no invented finite score.
    return t_success, None, None, False
