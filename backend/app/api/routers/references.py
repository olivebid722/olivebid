"""The reference library — past projects, and the ones comparable to a tender.

Two routers in one module because they are one feature seen from two sides.
``/references`` maintains the corpus; ``/tenders/{id}/references`` is what a
proposal actually calls, and it belongs under the tender because that is the
question being asked: *what have we done that resembles this?*

Indexing is enqueued, never done here. The encoder is 470 MB resident and lives
on the AI worker alone; loading it in the API to save a round trip would put it
in every web process, which is the arrangement the worker split exists to
avoid.
"""

from __future__ import annotations

import uuid as uuid_module
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, get_session, require_principal
from app.core.logging import get_logger
from app.db.models.reference import ProjectReference
from app.db.models.tender import Tender

logger = get_logger(__name__)

router = APIRouter(prefix="/references", tags=["references"])
tender_router = APIRouter(prefix="/tenders", tags=["references"])

__all__ = ["router", "tender_router"]

#: A recall is one vector search against a few hundred points. Anything
#: slower than this means the worker is cold or the index is unreachable,
#: and the caller is better told so than left waiting.
_RECALL_TIMEOUT_SECONDS = 30.0


class ReferenceWrite(BaseModel):
    title: str = Field(max_length=512)
    service_line: str = Field(max_length=64)
    client_label: str = Field(max_length=255)
    sector: str | None = Field(default=None, max_length=128)
    #: Naming rights are a contractual fact, so they are explicit and default
    #: to the safe answer. A reference created without saying anything is one
    #: whose client must not be named.
    client_nameable: bool = False
    client_name: str | None = Field(default=None, max_length=255)
    context: str | None = None
    solution: str | None = None
    outcome: str | None = None
    technologies: list[str] = Field(default_factory=list)
    year_start: int | None = Field(default=None, ge=1980, le=2100)
    year_end: int | None = Field(default=None, ge=1980, le=2100)
    duration_months: int | None = Field(default=None, ge=1, le=600)
    team_size: int | None = Field(default=None, ge=1, le=500)
    budget_band: str | None = Field(default=None, max_length=64)
    provenance: str = Field(default="internal", max_length=32)
    source_url: str | None = Field(default=None, max_length=1024)
    notes: str | None = None


def _as_dict(row: ProjectReference) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "title": row.title,
        "service_line": row.service_line,
        "sector": row.sector,
        "client_label": row.client_label,
        "client_nameable": row.client_nameable,
        # Withheld unless the contract allows it. The flag is not advice to the
        # caller, it is the gate: a client that may not be named is not sent to
        # a browser where a copy-paste would put it in a document.
        "client_name": row.client_name if row.client_nameable else None,
        "context": row.context,
        "solution": row.solution,
        "outcome": row.outcome,
        "technologies": list(row.technologies or ()),
        "year_start": row.year_start,
        "year_end": row.year_end,
        "duration_months": row.duration_months,
        "team_size": row.team_size,
        "budget_band": row.budget_band,
        "provenance": row.provenance,
        "source_url": row.source_url,
        "notes": row.notes,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def _enqueue_index(reference_id: str) -> None:
    """Best effort: a reference that fails to enqueue is still a saved record."""
    try:
        from app.workers.tasks.indexing import index_reference

        index_reference.apply_async(kwargs={"reference_id": reference_id}, queue="ai")
    except Exception as exc:
        logger.warning("api.reference_index_enqueue_failed", error=str(exc)[:200])


@router.get("", summary="List project references")
async def list_references(
    service_line: str | None = Query(default=None),
    sector: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    principal: Principal = Depends(require_principal),
) -> dict[str, Any]:
    query = select(ProjectReference).where(ProjectReference.tenant_id == principal.tenant)
    counter = (
        select(func.count())
        .select_from(ProjectReference)
        .where(ProjectReference.tenant_id == principal.tenant)
    )
    if service_line:
        query = query.where(ProjectReference.service_line == service_line)
        counter = counter.where(ProjectReference.service_line == service_line)
    if sector:
        query = query.where(ProjectReference.sector == sector)
        counter = counter.where(ProjectReference.sector == sector)

    total = (await session.execute(counter)).scalar_one()
    rows = (
        (
            await session.execute(
                query.order_by(ProjectReference.year_end.desc().nullslast())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_as_dict(row) for row in rows],
    }


@router.post("", status_code=status.HTTP_201_CREATED, summary="Add a project reference")
async def create_reference(
    payload: ReferenceWrite,
    session: AsyncSession = Depends(get_session),
    principal: Principal = Depends(require_principal),
) -> dict[str, Any]:
    if payload.client_name and not payload.client_nameable:
        # Refused rather than silently dropped. Somebody filled in a name and
        # expects it to be usable; storing it while never printing it would
        # look like the platform lost it.
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "client_name fourni alors que client_nameable est faux. "
                "Confirmez le droit de citation, ou laissez le nom vide et "
                "décrivez le client par son secteur dans client_label."
            ),
        )

    row = ProjectReference(
        tenant_id=principal.tenant, created_by=principal.identity, **payload.model_dump()
    )
    session.add(row)
    await session.flush()
    _enqueue_index(str(row.id))
    logger.info("api.reference_created", reference_id=str(row.id), line=row.service_line)
    return _as_dict(row)


@router.get("/{reference_id}", summary="Read one reference")
async def get_reference(
    reference_id: uuid_module.UUID,
    session: AsyncSession = Depends(get_session),
    principal: Principal = Depends(require_principal),
) -> dict[str, Any]:
    return _as_dict(await _load(session, reference_id, principal.tenant))


@router.patch("/{reference_id}", summary="Update a reference")
async def update_reference(
    reference_id: uuid_module.UUID,
    payload: ReferenceWrite,
    session: AsyncSession = Depends(get_session),
    principal: Principal = Depends(require_principal),
) -> dict[str, Any]:
    row = await _load(session, reference_id, principal.tenant)
    if payload.client_name and not payload.client_nameable:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="client_name fourni alors que client_nameable est faux.",
        )
    for field, value in payload.model_dump().items():
        setattr(row, field, value)
    await session.flush()
    # Re-indexed, not left alone: the passages describe the old wording until
    # they are replaced, and a recall would quote text the record no longer has.
    _enqueue_index(str(row.id))
    return _as_dict(row)


@router.delete(
    "/{reference_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a reference"
)
async def delete_reference(
    reference_id: uuid_module.UUID,
    session: AsyncSession = Depends(get_session),
    principal: Principal = Depends(require_principal),
) -> None:
    import anyio

    row = await _load(session, reference_id, principal.tenant)

    # The vectors go with the row. Leaving them is the defect the CV endpoint
    # carried: the record vanishes from the screen and keeps being recalled
    # into drafts, citing a project the firm has decided to stop claiming.
    from app.services.knowledge import remove_reference

    await anyio.to_thread.run_sync(lambda: remove_reference(str(reference_id)))
    await session.delete(row)
    logger.info("api.reference_deleted", reference_id=str(reference_id))


@tender_router.get(
    "/{tender_id}/references", summary="Past projects comparable to this tender"
)
async def references_for_tender(
    tender_id: uuid_module.UUID,
    limit: int = Query(default=3, ge=1, le=10),
    session: AsyncSession = Depends(get_session),
    principal: Principal = Depends(require_principal),
) -> dict[str, Any]:
    """What the proposal will cite as evidence.

    Returns an empty list rather than a weak match when nothing clears the
    floor. A proposal that cites a vaguely related project is worse than one
    that cites none: the buyer reads a citation as a claim, and a claim that
    does not survive a question costs more than a gap.
    """
    import anyio

    # Existence is checked here so a bad id answers 404 rather than occupying
    # an AI worker slot to discover the same thing.
    exists = (
        await session.execute(select(Tender.id).where(Tender.id == tender_id))
    ).first()
    if exists is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Tender not found.")

    # The search runs on the AI worker, never here.
    #
    # Calling `recall_references` in this process worked and put the API at
    # 765.8 MiB against its 768 MiB limit: the encoder is 470 MB resident, so
    # one endpoint quietly moved the model into the web process and left it
    # three megabytes from the OOM killer. The worker split exists exactly to
    # keep that model in the one container sized for it.
    from app.workers.celery_app import TASK_PRIORITY
    from app.workers.tasks.knowledge import recall_tender_references

    task = recall_tender_references.apply_async(
        kwargs={"tender_id": str(tender_id), "tenant": principal.tenant, "limit": limit},
        queue="ai",
        priority=TASK_PRIORITY["interactive"],
    )
    try:
        # Blocking on a Celery result blocks a thread, not the event loop.
        outcome = await anyio.to_thread.run_sync(
            lambda: task.get(timeout=_RECALL_TIMEOUT_SECONDS, propagate=True)
        )
    except Exception as exc:
        logger.warning(
            "api.reference_recall_failed", tender_uuid=str(tender_id), error=str(exc)[:200]
        )
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "La recherche de références est indisponible. Le worker IA "
                "démarre peut-être, ou l'index vectoriel est injoignable."
            ),
        ) from exc

    hits = outcome.get("hits") or []

    # Hydrated from the database rather than from the payload: the index holds
    # what was true when it was written, and a reference edited since would be
    # quoted with its old outcome.
    ids = [uuid_module.UUID(hit["reference_id"]) for hit in hits if hit.get("reference_id")]
    rows = {}
    if ids:
        found = (
            (
                await session.execute(
                    select(ProjectReference)
                    .where(ProjectReference.id.in_(ids))
                    .where(ProjectReference.tenant_id == principal.tenant)
                )
            )
            .scalars()
            .all()
        )
        rows = {str(row.id): row for row in found}

    items = []
    for hit in hits:
        row = rows.get(hit.get("reference_id"))
        if row is None:
            continue
        item = _as_dict(row)
        item["score"] = round(hit["score"], 3)
        item["passage"] = hit["passage"]
        items.append(item)

    return {"tender_id": str(tender_id), "total": len(items), "items": items}


async def _load(
    session: AsyncSession, reference_id: uuid_module.UUID, tenant: str
) -> ProjectReference:
    row = (
        await session.execute(
            select(ProjectReference)
            .where(ProjectReference.id == reference_id)
            .where(ProjectReference.tenant_id == tenant)
        )
    ).scalar_one_or_none()
    if row is None:
        # Deliberately indistinguishable from "belongs to another organisation".
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Reference not found.")
    return row
