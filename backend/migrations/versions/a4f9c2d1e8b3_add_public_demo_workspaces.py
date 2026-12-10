"""add public demo workspaces and tenant isolation columns

Revision ID: a4f9c2d1e8b3
Revises: 38a538615891
Create Date: 2026-12-10 06:25:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a4f9c2d1e8b3"
down_revision: str | None = "38a538615891"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "demo_workspaces",
        sa.Column("join_code", sa.String(length=32), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_demo_workspaces_expires_at"), "demo_workspaces", ["expires_at"], unique=False
    )
    op.create_index(
        op.f("ix_demo_workspaces_join_code"), "demo_workspaces", ["join_code"], unique=True
    )

    op.drop_constraint("uq_crews_demo_label", "crews", type_="unique")
    op.add_column("crews", sa.Column("workspace_id", sa.UUID(), nullable=True))
    op.create_index(op.f("ix_crews_workspace_id"), "crews", ["workspace_id"], unique=False)
    op.create_foreign_key(
        "fk_crews_workspace_id",
        "crews",
        "demo_workspaces",
        ["workspace_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "uq_crews_private_demo_label",
        "crews",
        ["demo_label"],
        unique=True,
        postgresql_where=sa.text("workspace_id IS NULL"),
    )
    op.create_index(
        "uq_crews_workspace_demo_label",
        "crews",
        ["workspace_id", "demo_label"],
        unique=True,
        postgresql_where=sa.text("workspace_id IS NOT NULL"),
    )

    op.drop_index(op.f("ix_facilities_fixture_key"), table_name="facilities")
    op.create_index(op.f("ix_facilities_fixture_key"), "facilities", ["fixture_key"], unique=False)
    op.add_column("facilities", sa.Column("workspace_id", sa.UUID(), nullable=True))
    op.create_index(
        op.f("ix_facilities_workspace_id"), "facilities", ["workspace_id"], unique=False
    )
    op.create_foreign_key(
        "fk_facilities_workspace_id",
        "facilities",
        "demo_workspaces",
        ["workspace_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "uq_facilities_private_fixture_key",
        "facilities",
        ["fixture_key"],
        unique=True,
        postgresql_where=sa.text("workspace_id IS NULL"),
    )
    op.create_index(
        "uq_facilities_workspace_fixture_key",
        "facilities",
        ["workspace_id", "fixture_key"],
        unique=True,
        postgresql_where=sa.text("workspace_id IS NOT NULL"),
    )

    op.add_column("incidents", sa.Column("workspace_id", sa.UUID(), nullable=True))
    op.create_index(op.f("ix_incidents_workspace_id"), "incidents", ["workspace_id"], unique=False)
    op.create_foreign_key(
        "fk_incidents_workspace_id",
        "incidents",
        "demo_workspaces",
        ["workspace_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.add_column("users", sa.Column("workspace_id", sa.UUID(), nullable=True))
    op.add_column(
        "users",
        sa.Column("is_public_demo", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.alter_column("users", "is_public_demo", server_default=None)
    op.create_index(op.f("ix_users_workspace_id"), "users", ["workspace_id"], unique=False)
    op.create_foreign_key(
        "fk_users_workspace_id",
        "users",
        "demo_workspaces",
        ["workspace_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_check_constraint(
        "ck_users_public_demo_never_admin",
        "users",
        "(NOT is_public_demo AND workspace_id IS NULL) OR role != 'ADMIN'",
    )
    op.create_check_constraint(
        "ck_users_public_demo_workspace_pair",
        "users",
        "is_public_demo = (workspace_id IS NOT NULL)",
    )


def downgrade() -> None:
    bind = op.get_bind()
    remaining = bind.execute(
        sa.text(
            """
            SELECT (
                (SELECT count(*) FROM demo_workspaces)
                + (SELECT count(*) FROM users WHERE is_public_demo IS TRUE OR workspace_id IS NOT NULL)
                + (SELECT count(*) FROM crews WHERE workspace_id IS NOT NULL)
                + (SELECT count(*) FROM facilities WHERE workspace_id IS NOT NULL)
                + (SELECT count(*) FROM incidents WHERE workspace_id IS NOT NULL)
            )
            """
        )
    ).scalar_one()
    if remaining:
        raise RuntimeError(
            "Unsafe downgrade aborted: public demo workspace records exist. "
            "Purge all public demo workspaces cleanly (`python -m app.cli.purge_public_workspaces --all --confirm`) "
            "before downgrading this migration."
        )

    op.drop_constraint("ck_users_public_demo_workspace_pair", "users", type_="check")
    op.drop_constraint("ck_users_public_demo_never_admin", "users", type_="check")
    op.drop_constraint("fk_users_workspace_id", "users", type_="foreignkey")
    op.drop_index(op.f("ix_users_workspace_id"), table_name="users")
    op.drop_column("users", "is_public_demo")
    op.drop_column("users", "workspace_id")

    op.drop_constraint("fk_incidents_workspace_id", "incidents", type_="foreignkey")
    op.drop_index(op.f("ix_incidents_workspace_id"), table_name="incidents")
    op.drop_column("incidents", "workspace_id")

    op.drop_index("uq_facilities_workspace_fixture_key", table_name="facilities")
    op.drop_index("uq_facilities_private_fixture_key", table_name="facilities")
    op.drop_constraint("fk_facilities_workspace_id", "facilities", type_="foreignkey")
    op.drop_index(op.f("ix_facilities_workspace_id"), table_name="facilities")
    op.drop_column("facilities", "workspace_id")
    op.drop_index(op.f("ix_facilities_fixture_key"), table_name="facilities")
    op.create_index(op.f("ix_facilities_fixture_key"), "facilities", ["fixture_key"], unique=True)

    op.drop_index("uq_crews_workspace_demo_label", table_name="crews")
    op.drop_index("uq_crews_private_demo_label", table_name="crews")
    op.drop_constraint("fk_crews_workspace_id", "crews", type_="foreignkey")
    op.drop_index(op.f("ix_crews_workspace_id"), table_name="crews")
    op.drop_column("crews", "workspace_id")
    op.create_unique_constraint("uq_crews_demo_label", "crews", ["demo_label"])

    op.drop_index(op.f("ix_demo_workspaces_join_code"), table_name="demo_workspaces")
    op.drop_index(op.f("ix_demo_workspaces_expires_at"), table_name="demo_workspaces")
    op.drop_table("demo_workspaces")
