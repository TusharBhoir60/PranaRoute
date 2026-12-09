"""Alembic environment configuration."""

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import Connection, make_url

# Add backend to path - must be first to override any installed 'app' package
BACKEND_PATH = Path(__file__).parent.parent
sys.path.insert(0, str(BACKEND_PATH))

from app.core.config import settings  # noqa: E402
from app.models import coordination, events, facility, incident, user  # noqa: E402,F401
from app.models.base import Base  # noqa: E402

# Alembic Config object
config = context.config

# Database URL: an explicit ALEMBIC_DATABASE_URL wins (used by the test suite
# against the disposable test database), otherwise the app setting is used.
# Migrations always run on a synchronous driver.
database_url = make_url(os.environ.get("ALEMBIC_DATABASE_URL") or settings.database_url)
if database_url.drivername == "postgresql+asyncpg":
    ssl = database_url.query.get("ssl")
    if ssl:
        database_url = database_url.difference_update_query(["ssl"]).update_query_dict(
            {"sslmode": ssl}
        )
    database_url = database_url.set(drivername="postgresql+psycopg")
elif database_url.drivername == "postgresql":
    database_url = database_url.set(drivername="postgresql+psycopg")

# Interpret the config file for Python logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Target metadata
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    context.configure(
        url=database_url,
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
        database_url,
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        do_run_migrations(connection)

    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
