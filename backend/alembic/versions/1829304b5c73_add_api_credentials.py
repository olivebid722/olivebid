"""API keys the user brings, instead of keys the operator configures.

The platform ships with no provider key and works without one. But a client
who has an OpenAI or Anthropic account should not have to edit a `.env` and
restart containers to use it — the connectors settled this years ago, where a
portal's password is a credential and not configuration, and a model provider
is the same kind of thing.

One active key per purpose per organisation. Rotating replaces it; no history
is kept, because a superseded secret is a liability rather than an audit
record.

The secret is a Fernet ciphertext, keyed outside the database. `hint` holds
the last four characters in clear — enough to tell two keys apart, useless to
whoever steals it.

Revision ID: 1829304b5c73
Revises: 1729304b5c72
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "1829304b5c73"
down_revision: str | None = "1729304b5c72"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "api_credentials",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", sa.String(64), nullable=False, server_default="default"),
        sa.Column("purpose", sa.String(16), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("base_url", sa.String(512), nullable=True),
        sa.Column("model", sa.String(128), nullable=True),
        sa.Column("secret", sa.LargeBinary(), nullable=False),
        sa.Column("hint", sa.String(8), nullable=False, server_default=""),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_check", sa.String(16), nullable=False, server_default="unknown"),
        sa.Column("last_check_detail", sa.Text(), nullable=True),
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
        sa.UniqueConstraint("tenant_id", "purpose", name="uq_credential_tenant_purpose"),
        comment="Provider API keys supplied by the user, encrypted at rest.",
    )
    op.create_index("ix_api_credentials_tenant", "api_credentials", ["tenant_id"])


def downgrade() -> None:
    op.drop_index("ix_api_credentials_tenant", table_name="api_credentials")
    op.drop_table("api_credentials")
