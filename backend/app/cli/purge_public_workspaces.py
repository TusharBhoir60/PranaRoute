"""Safely inspect or purge isolated public demo workspaces before rollback or downgrade."""

import argparse
import asyncio
import logging

from app.core.database import async_session_maker
from app.services.workspace import count_public_demo_records, purge_all_public_demo_workspaces

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Inspect or purge public demo workspaces.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Report remaining public demo records without modifying the database.",
    )
    parser.add_argument(
        "--assert-clean",
        action="store_true",
        help="Exit non-zero if any public demo workspace records remain.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Purge both active and expired public demo workspaces.",
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Required confirmation flag to execute a purge.",
    )
    return parser.parse_args(argv)


async def _run(args: argparse.Namespace) -> int:
    async with async_session_maker() as session:
        if args.all:
            if not args.confirm:
                raise SystemExit("Refusing purge without explicit --confirm flag.")
            purged = await purge_all_public_demo_workspaces(session)
            await session.commit()
            counts = await count_public_demo_records(session)
            logger.info("Purged %d public demo workspace(s); remaining=%s", purged, counts)
            return 1 if (args.assert_clean and counts["total"] > 0) else 0

        counts = await count_public_demo_records(session)
        logger.info("Public demo workspace record counts: %s", counts)
        if args.assert_clean and counts["total"] > 0:
            return 1
        return 0


def main() -> None:
    args = _parse_args()
    raise SystemExit(asyncio.run(_run(args)))


if __name__ == "__main__":
    main()
