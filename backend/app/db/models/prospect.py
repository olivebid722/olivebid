"""What the agent found about a buyer, and how it got there.

Stored rather than recomputed, for three reasons that all turned out to
matter.

**A demonstration must not depend on a free tier.** The agent makes eight calls
and five web requests per run; a rate limit, a quota or a flaky network turns a
live demo into an apology. The dossier is produced once, reviewed, and replayed
from this row.

**The trace is part of the evidence.** A commercial team reading "secteur :
télécommunications" has to be able to see which page said so, and a reviewer
has to be able to see that the agent searched four times before finding it.
Keeping only the conclusions would make the dossier indistinguishable from a
model's unaided opinion, which is exactly what it must not be mistaken for.

**A refusal is a result.** `entity_confirmed = false` with no facts is the
honest outcome for a buyer with no web presence, and it is worth keeping: it
tells the next person not to bother looking, and it distinguishes "we found
nothing" from "nobody has asked yet".
"""

from __future__ import annotations

import uuid as uuid_module

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType, TimestampMixin

__all__ = ["ProspectDossier"]


class ProspectDossier(Base, TimestampMixin):
    """One agent run against one buyer."""

    __tablename__ = "prospect_dossiers"
    __table_args__ = (
        Index("ix_prospect_dossiers_tender", "tender_id", "created_at"),
        Index("ix_prospect_dossiers_tenant_status", "tenant_id", "status"),
        {"comment": "Prospect research produced by the agent, with its trace."},
    )

    id: Mapped[uuid_module.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid_module.uuid4
    )
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, default="default")

    #: `SET NULL`, like every other foreign key in this platform: a tender
    #: purged on its retention clock must not erase the research somebody did
    #: on the buyer, who will publish again.
    tender_id: Mapped[uuid_module.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("tenders.id", ondelete="SET NULL"), nullable=True
    )
    #: Copied, for the same reason the shortlist copies its labels: the row has
    #: to say who it is about once the tender is gone.
    buyer: Mapped[str] = mapped_column(String(512), nullable=False)
    subject: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    #: `pending` | `ok` | `empty` | `failed`
    #:
    #: `empty` is not `failed`. The agent ran, spent its budget and found
    #: nothing it could attribute to this buyer — a result, and a different one
    #: from an unreachable provider.
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")

    #: The schema-checked dossier. Keys the model invented are dropped before
    #: they reach here, and so is any fact with no source.
    facts: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    #: Every tool call, in order, with what it returned.
    trace: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)

    #: Whether any page actually named this buyer. False with facts present is
    #: impossible by construction — the service drops them — so this reads as
    #: "the dossier below is about the right organisation".
    entity_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    #: `complete` | `iterations` | `tokens` | `failed` | `entity_not_found`
    stop_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)
    #: `native` | `json_text` — a dossier produced through the text fallback is
    #: not evidence that the provider supports tool calling.
    protocol: Mapped[str | None] = mapped_column(String(16), nullable=True)

    iterations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tokens_in: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    #: Which model answered, and where the facts were searched. A dossier from
    #: six months ago was produced by a specific pair, and neither name will
    #: mean then what it means now.
    model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    search_provider: Mapped[str | None] = mapped_column(String(32), nullable=True)

    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(128), nullable=True)

    @property
    def tokens_total(self) -> int:
        return (self.tokens_in or 0) + (self.tokens_out or 0)
