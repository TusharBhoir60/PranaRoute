"""Alembic environment configuration."""

import sys
from pathlib import Path
from logging.config import fileConfig

from sqlalchemy import pool, create_engine
from sqlalchemy.engine import Connection

from alembic import context

# Add backend to path - must be first to override any installed 'app' package
BACKEND_PATH = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND_PATH))

from app.core.config import settings  # noqa: E402
from app.models.base import Base  # noqa: E402
from app.models import user, facility, incident, coordination, events  # noqa: E402,F401

# Alembic Config object
config = context.config

# Override sqlalchemy.url from settings - use synchronous driver for migrations
# Use port 5433 for local development (Docker mapped port)
database_url = settings.DATABASE_URL.replace("+asyncpg", "").replace("+psycopg", "")
if "+psycopg" in settings.DATABASE_URL:
    database_url = database_url.replace("postgresql+psycopg://", "postgresql+psycopg2://")
# Override port for local development
database_url = database_url.replace(":5432/", ":5433/")
config.set_main_option("sqlalchemy.url", database_url)

# Interpret the config file for Python logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Target metadata
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Run migrations with a connection."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = create_engine(
        config.get_main_option("sqlalchemy.url"),
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        do_run_migrations(connection)

    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()