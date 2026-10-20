"""Recalling what the firm has already delivered.

The counterpart of :mod:`app.services.memory`. That one remembers how the firm
*writes*; this one remembers what it has *done*. Keeping them apart is the
whole reason there are two collections — a sentence recalled for its phrasing
and a project recalled as proof are different claims, and merging them lets a
turn of phrase be cited as experience.

Three rules, and they are the same shape as the ones the document module
already answers to:

**Recall never invents a reference.** A hit below the floor is dropped rather
than ranked last. A proposal that cites a vaguely related project is worse than
one that cites none, because the buyer reads the citation as a claim.

**The client name is never indexed.** ``searchable_text`` on the model puts in
``client_label`` and leaves out ``client_name``, so a recall result cannot
carry a protected name into a draft by accident. Whether a name may be printed
is decided at render time, from ``client_nameable``, not from whether a name
happens to be lying around.

**Every failure returns nothing.** No collection, no encoder, an unreachable
store — the only correct reaction is to produce the document without
references, exactly as the platform behaves without an LLM.
"""

from __future__ import annotations

import uuid as uuid_module
from dataclasses import dataclass

from app.core.logging import get_logger

logger = get_logger(__name__)

__all__ = ["RetrievedReference", "index_reference", "recall_references", "remove_reference"]

#: How many references a proposal may lean on. A deck slide holds three
#: comparable missions before it stops being read; more would be padding, and
#: padding is what makes a reader doubt the first one.
_RECALL_LIMIT = 3

#: Below this, the project is not comparable. Higher than the 0.35 used for
#: past responses, deliberately: a phrasing that is only loosely relevant still
#: reads fine, where a project that is only loosely relevant is a false claim.
_MIN_SCORE = 0.45


@dataclass(slots=True)
class RetrievedReference:
    """One past project the index considers comparable."""

    reference_id: str
    text: str
    score: float
    title: str | None
    client_label: str | None
    service_line: str | None


def _point_id(reference_id: str, position: int) -> str:
    return str(uuid_module.uuid5(uuid_module.NAMESPACE_URL, f"ref:{reference_id}:{position}"))


def index_reference(
    *,
    reference_id: str,
    text: str,
    tenant: str,
    title: str | None = None,
    client_label: str | None = None,
    service_line: str | None = None,
) -> int:
    """Index one project reference. Returns the number of passages written.

    Failure is logged and swallowed: the row is the record, and losing its
    vectors must never fail the write that created it. The passages can always
    be rebuilt from the row; the row cannot be rebuilt from the passages.
    """
    if not text or not text.strip():
        return 0

    try:
        from app.services.chunking import chunk_text
        from app.services.embeddings import get_embedder
        from app.services.vectors import VectorPoint, get_vector_store

        chunks = chunk_text(text)
        if not chunks:
            return 0

        embedder = get_embedder()
        store = get_vector_store()
        vectors = embedder.encode_many([chunk.text for chunk in chunks])

        points = [
            VectorPoint(
                # Deterministic, so re-indexing an edited reference overwrites
                # its passages instead of leaving the old wording searchable.
                id=_point_id(reference_id, chunk.index),
                vector=vector,
                payload={
                    "tenant_id": tenant,
                    "owner_id": reference_id,
                    "title": title or "",
                    "client_label": client_label or "",
                    "service_line": service_line or "",
                    "position": chunk.index,
                    "text": chunk.text,
                },
            )
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]
        # Cleared first: overwriting by id handles a reference that grew, but
        # one that was shortened would keep its tail indexed and recallable.
        store.delete_owner(store.reference_collection, reference_id)
        written = store.upsert(
            store.reference_collection, points, dimensions=embedder.dimensions
        )
    except Exception as exc:
        logger.warning(
            "knowledge.index_failed", reference_id=reference_id, error=str(exc)[:200]
        )
        return 0

    logger.info("knowledge.reference_indexed", reference_id=reference_id, passages=written)
    return written


def remove_reference(reference_id: str) -> bool:
    """Drop a reference's passages.

    Called when the row goes. Deleting the record while its text stays
    searchable is the same defect the CV endpoint had: the evidence disappears
    from the screen and keeps being recalled into drafts.
    """
    try:
        from app.services.vectors import get_vector_store

        store = get_vector_store()
        store.delete_owner(store.reference_collection, reference_id)
    except Exception as exc:
        logger.error(
            "knowledge.remove_failed", reference_id=reference_id, error=str(exc)[:200]
        )
        return False
    return True


def recall_references(
    query: str, *, tenant: str, limit: int = _RECALL_LIMIT
) -> list[RetrievedReference]:
    """Past projects comparable to this consultation."""
    if not query or not query.strip():
        return []

    try:
        from app.services.embeddings import get_embedder
        from app.services.vectors import get_vector_store

        store = get_vector_store()
        embedder = get_embedder()
        hits = store.search(
            store.reference_collection,
            embedder.encode(query),
            tenant=tenant,
            limit=limit,
            min_score=_MIN_SCORE,
        )
    except Exception as exc:
        logger.info("knowledge.recall_unavailable", error=str(exc)[:200])
        return []

    found = [
        RetrievedReference(
            reference_id=str(hit.payload.get("owner_id") or ""),
            text=hit.text,
            score=hit.score,
            title=(hit.payload.get("title") or None),
            client_label=(hit.payload.get("client_label") or None),
            service_line=(hit.payload.get("service_line") or None),
        )
        for hit in hits
    ]
    logger.info("knowledge.recalled", found=len(found))
    return found
