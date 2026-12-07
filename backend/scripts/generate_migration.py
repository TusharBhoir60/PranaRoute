#!/usr/bin/env python
"""Script to generate Alembic migration."""

import subprocess
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.config import settings


def generate_migration(message: str) -> None:
    """Generate a new migration."""
    result = subprocess.run(
        [
            "alembic",
            "revision",
            "--autogenerate",
            "-m",
            message,
        ],
        cwd=Path(__file__).parent.parent,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"Error generating migration: {result.stderr}")
        sys.exit(1)
    print(result.stdout)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python generate_migration.py <message>")
        sys.exit(1)
    generate_migration(" ".join(sys.argv[1:]))