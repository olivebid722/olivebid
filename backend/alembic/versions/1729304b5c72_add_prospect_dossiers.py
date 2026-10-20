"""What the agent found about a buyer, kept rather than recomputed.

Three reasons the run is stored instead of replayed on demand.

A demonstration must not depend on a free tier: the agent makes eight model
calls and five web requests, and a quota or a flaky network turns a live demo
into an apology. The trace is part of the evidence — a reader has to see which
page said "télécommunications", and a reviewer has to see that the agent
searched four times before finding it. And a refusal is a result:
``entity_confirmed = false`` with no facts says the buyer has no web presence
worth the name, which is worth keeping and is not the same as nobody having
looked.

``tender_id`` is ``SET NULL`` like every other foreign key here. A tender
purged on its retention clock must not erase research about a buyer who will
publish again.

Revision ID: 1729304b5c72
Revises: 1629304b5c71
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "1729304b5c72"
down_revision: str | None = "1629304b5c71"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "prospect_dossiers",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False, server_default="default"),
        sa.Column(
            "tender_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("tenders.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("buyer", sa.String(512), nullable=False),
        sa.Column("subject", sa.String(1024), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("facts", _JSON, nullable=False, server_default="{}"),
        sa.Column("trace", _JSON, nullable=False, server_default="[]"),
        sa.Column(
            "entity_confirmed", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("stop_reason", sa.String(32), nullable=True),
        sa.Column("protocol", sa.String(16), nullable=True),
        sa.Column("iterations", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tokens_in", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tokens_out", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("model", sa.String(128), nullable=True),
        sa.Column("search_provider", sa.String(32), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(128), nullable=True),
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
        comment="Prospect research produced by the agent, with its trace.",
    )
    op.create_index(
        "ix_prospect_dossiers_tender", "prospect_dossiers", ["tender_id", "created_at"]
    )
    op.create_index(
        "ix_prospect_dossiers_tenant_status", "prospect_dossiers", ["tenant_id", "status"]
    )


def downgrade() -> None:
    op.drop_index("ix_prospect_dossiers_tenant_status", table_name="prospect_dossiers")
    op.drop_index("ix_prospect_dossiers_tender", table_name="prospect_dossiers")
    op.drop_table("prospect_dossiers")
