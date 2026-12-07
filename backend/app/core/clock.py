"""Server clock utilities for authoritative timestamps.

Per MASTER_PLAN: Use database wall clock captured after lock waits,
not transaction-start now() for expiry.
"""

from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def get_server_time(db: AsyncSession) -> datetime:
    """Get authoritative server timestamp from database.

    Uses clock_timestamp() which returns the actual current time
    (not transaction start time like now()).
    """
    result = await db.execute(text("SELECT clock_timestamp()"))
    return result.scalar_one()


async def get_server_time_utc(db: AsyncSession) -> datetime:
    """Get authoritative server timestamp in UTC."""
    server_time = await get_server_time(db)
    if server_time.tzinfo is None:
        return server_time.replace(tzinfo=timezone.utc)
    return server_time.astimezone(timezone.utc)


def utc_now() -> datetime:
    """Get current UTC time (for non-critical timestamps)."""
    return datetime.now(timezone.utc)
