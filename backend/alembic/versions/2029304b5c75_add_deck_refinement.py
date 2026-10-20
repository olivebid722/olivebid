"""Editing a deck's prose by prompt, with the trail that makes it reviewable.

``render_context`` is the dictionary the slides were filled from. Stored
because the alternative is rebuilding it on every edit, and rebuilding re-runs
the reference recall — so changing one sentence could silently swap the
projects cited three slides away.

``refinements`` is the append-only history: which field, what was asked, what
it said before, what it says now, and whether the guard accepted it. A refusal
is recorded too. The point of a human-in-the-loop feature is not that a model
rewrote something, it is that somebody can see what it rewrote and on whose
instruction — and that a rewrite which tried to invent a fact left a trace
rather than disappearing.

Only a draft can be refined. An approved document is immutable by design, and
nothing here changes that.

Revision ID: 2029304b5c75
Revises: 1929304b5c74
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "2029304b5c75"
down_revision: str | None = "1929304b5c74"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.add_column(
        "generated_documents",
        sa.Column("render_context", _JSON, nullable=False, server_default="{}"),
    )
    op.add_column(
        "generated_documents",
        sa.Column("refinements", _JSON, nullable=False, server_default="[]"),
    )


def downgrade() -> None:
    op.drop_column("generated_documents", "refinements")
    op.drop_column("generated_documents", "render_context")
