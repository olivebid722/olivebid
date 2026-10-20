"""The deck's PDF companion, stored beside it.

Produced in the same pass as the .pptx, from the same render context, and kept
as a second object rather than converted on demand. Two reasons.

Converting would have meant LibreOffice headless in the image — about 400 MB
for one output format. Rendering twice from one context costs a 200 KB pure
Python dependency and guarantees the two agree, because neither is derived
from the other.

And the context is not stored anywhere. Rebuilding it at download time would
re-run the reference recall against the vector index, so a PDF fetched a week
after the deck could cite different projects than the slides it claims to
mirror. Writing both at generation removes the question.

Revision ID: 1929304b5c74
Revises: 1829304b5c73
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "1929304b5c74"
down_revision: str | None = "1829304b5c73"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "generated_documents",
        sa.Column("pdf_storage_key", sa.String(1024), nullable=True),
    )
    op.add_column(
        "generated_documents", sa.Column("pdf_size_bytes", sa.Integer(), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("generated_documents", "pdf_size_bytes")
    op.drop_column("generated_documents", "pdf_storage_key")
