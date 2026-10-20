"""A past project, as a commercial proposal needs to cite it.

Modules 1 and 2 answer "is this consultation ours" and "who would we staff on
it". Neither answers the question a buyer actually asks first: *have you done
this before?* A proposal that leads with CVs is answering an interview
question; one that leads with a comparable mission is answering the tender.

So this is the third corpus, beside tenders and CVs, and it is the one the deck
is built from.

**Why the client name is three fields and not one.** Most consulting contracts
restrict naming the client, and the restriction differs per engagement: some
may be named outright, some only as "a luxury goods group", some not mentioned
at all. A single `client` column forces a choice at write time and loses the
distinction, and the mistake it produces is the expensive kind — a client named
in a proposal that was not supposed to be. ``client_label`` is therefore always
safe to print, ``client_name`` exists only when ``client_nameable`` is true, and
the renderer reads the flag rather than guessing from whether a name is
present.

**Why outcomes are a column and not prose.** "Migrated to Snowflake" is an
activity; "cut the nightly refresh from 6 h to 40 min" is an argument. The
field is nullable because not every mission produced a number worth quoting,
and an empty cell a reader can question beats an invented figure they cannot.
"""

from __future__ import annotations

import uuid as uuid_module

from sqlalchemy import Boolean, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, StringArray, TimestampMixin

__all__ = ["ProjectReference"]


class ProjectReference(Base, TimestampMixin):
    """One delivered project, usable as evidence in a proposal."""

    __tablename__ = "project_references"
    __table_args__ = (
        Index("ix_project_references_tenant_line", "tenant_id", "service_line"),
        Index("ix_project_references_sector", "tenant_id", "sector"),
        {"comment": "Past projects — the evidence a commercial proposal is built on."},
    )

    id: Mapped[uuid_module.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid_module.uuid4
    )
    #: Same boundary as CVs, shortlists and templates: a reference names a
    #: firm's clients and is among the most confidential things it owns.
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, default="default")

    title: Mapped[str] = mapped_column(String(512), nullable=False)

    #: One of the service lines in `config/scoring.yaml`. A plain string rather
    #: than an enum because the catalogue is configuration: adding a line must
    #: stay a YAML edit, and an enum here would quietly make it a migration.
    service_line: Mapped[str] = mapped_column(String(64), nullable=False)
    sector: Mapped[str | None] = mapped_column(String(128), nullable=True)

    #: Always printable. "Une maison de maroquinerie française", "un groupe de
    #: distribution spécialisée".
    client_label: Mapped[str] = mapped_column(String(255), nullable=False)
    #: Whether the contract allows naming the client in a submitted document.
    client_nameable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    #: Only meaningful when `client_nameable` is true.
    client_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    #: The three paragraphs a reference slide is made of.
    context: Mapped[str | None] = mapped_column(Text, nullable=True)
    solution: Mapped[str | None] = mapped_column(Text, nullable=True)
    outcome: Mapped[str | None] = mapped_column(Text, nullable=True)

    technologies: Mapped[list[str]] = mapped_column(
        StringArray, nullable=False, default=list
    )

    year_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    year_end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    team_size: Mapped[int | None] = mapped_column(Integer, nullable=True)

    #: Free text — "100 à 250 k€" — rather than a number. A band is what a firm
    #: is willing to disclose, and storing 187_400 would invite printing it.
    budget_band: Mapped[str | None] = mapped_column(String(64), nullable=True)

    #: Where this record came from, in one word: `public` for a reference
    #: derived from something the firm already publishes, `internal` for one
    #: entered by hand, `seed` for the demonstration corpus. It is what lets a
    #: reader tell an argument that can be checked from one that must be
    #: trusted.
    provenance: Mapped[str] = mapped_column(String(32), nullable=False, default="internal")
    source_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    created_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    def searchable_text(self) -> str:
        """What gets chunked and embedded.

        The client label is included and the client *name* is not, even when it
        may be named: the index is matched against consultation text, where
        "une maison de maroquinerie" earns a hit on a luxury brief and the
        brand name earns nothing. Keeping the name out of the vectors also
        means a recall result cannot leak it into a draft by accident.
        """
        parts = [
            self.title,
            self.service_line,
            self.sector or "",
            self.client_label,
            self.context or "",
            self.solution or "",
            self.outcome or "",
            " ".join(self.technologies or ()),
        ]
        return "\n".join(part for part in parts if part)
