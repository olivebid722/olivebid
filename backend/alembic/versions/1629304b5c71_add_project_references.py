"""The third corpus: what the firm has already delivered.

Tenders say what is being asked for and CVs say who could do it. Neither says
whether the firm has done it before, which is the first thing a buyer wants to
know and the thing a commercial proposal is actually built on.

The client is split across three columns on purpose. Naming rights differ per
engagement — some clients may be cited, some only as "a luxury goods group",
some not at all — and a single ``client`` column forces that decision at write
time, where the failure mode is a client named in a submitted document who
should not have been. ``client_label`` is always safe to print;
``client_name`` exists only alongside ``client_nameable``.

No foreign keys. A reference is not derived from a tender in this base: it
records work delivered, which may predate the platform entirely and must
survive any retention purge applied to detection data.

Revision ID: 1629304b5c71
Revises: 1529304b5c70
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "1629304b5c71"
down_revision: str | None = "1529304b5c70"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "project_references",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False, server_default="default"),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("service_line", sa.String(64), nullable=False),
        sa.Column("sector", sa.String(128), nullable=True),
        sa.Column("client_label", sa.String(255), nullable=False),
        sa.Column(
            "client_nameable", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("client_name", sa.String(255), nullable=True),
        sa.Column("context", sa.Text(), nullable=True),
        sa.Column("solution", sa.Text(), nullable=True),
        sa.Column("outcome", sa.Text(), nullable=True),
        sa.Column(
            "technologies",
            postgresql.ARRAY(sa.String()).with_variant(sa.JSON(), "sqlite"),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("year_start", sa.Integer(), nullable=True),
        sa.Column("year_end", sa.Integer(), nullable=True),
        sa.Column("duration_months", sa.Integer(), nullable=True),
        sa.Column("team_size", sa.Integer(), nullable=True),
        sa.Column("budget_band", sa.String(64), nullable=True),
        sa.Column("provenance", sa.String(32), nullable=False, server_default="internal"),
        sa.Column("source_url", sa.String(1024), nullable=True),
        sa.Column("created_by", sa.String(128), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        comment="Past projects — the evidence a commercial proposal is built on.",
    )
    op.create_index(
        "ix_project_references_tenant_line",
        "project_references",
        ["tenant_id", "service_line"],
    )
    op.create_index(
        "ix_project_references_sector", "project_references", ["tenant_id", "sector"]
    )


def downgrade() -> None:
    op.drop_index("ix_project_references_sector", table_name="project_references")
    op.drop_index("ix_project_references_tenant_line", table_name="project_references")
    op.drop_table("project_references")
