"""Prospect research: launch one, read the last one.

Asynchronous on purpose, where the reference recall next door is synchronous.
A recall is one vector search and answers in tens of milliseconds; an agent run
is eight model calls and five web requests and took twenty to sixty seconds in
testing. Holding an HTTP connection open for that is how a demonstration ends
on a gateway timeout in front of a jury.

So the row is created here in `pending`, the task is queued, and the interface
polls. That also makes "launched, still running" a state the screen can show,
which it could not if the row only appeared once the agent was done.
"""

from __future__ import annotations

import uuid as uuid_module
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, get_session, require_principal
from app.core.logging import get_logger
from app.db.models.prospect import ProspectDossier
from app.db.models.tender import Tender

logger = get_logger(__name__)
router = APIRouter(prefix="/tenders", tags=["prospect"])

__all__ = ["router"]


class ResearchRequest(BaseModel):
    #: Overrides the buyer read from the tender. A notice sometimes names a
    #: purchasing body where the real client is its parent, and the person
    #: launching the research knows which one they mean.
    buyer: str | None = Field(default=None, max_length=512)


def _as_dict(row: ProspectDossier) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "tender_id": str(row.tender_id) if row.tender_id else None,
        "buyer": row.buyer,
        "subject": row.subject,
        "status": row.status,
        "facts": row.facts or {},
        "trace": row.trace or [],
        "entity_confirmed": row.entity_confirmed,
        "stop_reason": row.stop_reason,
        "protocol": row.protocol,
        "iterations": row.iterations,
        "tokens_in": row.tokens_in,
        "tokens_out": row.tokens_out,
        "model": row.model,
        "search_provider": row.search_provider,
        "error": row.error,
        "created_by": row.created_by,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


@router.post(
    "/{tender_id}/prospect",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Launch prospect research on this tender's buyer",
)
async def launch_research(
    tender_id: uuid_module.UUID,
    payload: ResearchRequest | None = None,
    session: AsyncSession = Depends(get_session),
    principal: Principal = Depends(require_principal),
) -> dict[str, Any]:
    row = (
        await session.execute(
            select(Tender.title, Tender.buyer).where(Tender.id == tender_id)
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Tender not found.")

    title, tender_buyer = row
    buyer = (payload.buyer if payload else None) or tender_buyer
    if not buyer:
        # Refused rather than guessed. An agent pointed at an empty name
        # searches for nothing and confidently reports on whatever it finds —
        # which is exactly the entity confusion the service guards against.
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Cet avis ne nomme pas d'acheteur. Précisez-le dans la requête : "
                "l'agent a besoin d'un nom pour vérifier qu'il lit les bonnes pages."
            ),
        )

    dossier = ProspectDossier(
        tenant_id=principal.tenant,
        tender_id=tender_id,
        buyer=buyer,
        subject=title,
        status="pending",
        created_by=principal.identity,
    )
    session.add(dossier)
    await session.flush()

    try:
        from app.workers.celery_app import TASK_PRIORITY
        from app.workers.tasks.knowledge import research_tender_prospect

        research_tender_prospect.apply_async(
            kwargs={"dossier_id": str(dossier.id)},
            queue="ai",
            priority=TASK_PRIORITY["interactive"],
        )
    except Exception as exc:
        # The row stays, in `failed`, so the screen shows an attempt that did
        # not start rather than nothing at all.
        dossier.status = "failed"
        dossier.error = f"enqueue: {type(exc).__name__}"
        logger.warning("api.prospect_enqueue_failed", error=str(exc)[:200])

    logger.info(
        "api.prospect_launched",
        tender_uuid=str(tender_id),
        buyer=buyer[:80],
        actor=principal.identity,
    )
    return _as_dict(dossier)


@router.get("/{tender_id}/prospect", summary="The latest prospect dossier")
async def read_research(
    tender_id: uuid_module.UUID,
    session: AsyncSession = Depends(get_session),
    principal: Principal = Depends(require_principal),
) -> dict[str, Any]:
    """The most recent run, or 404 when nobody has launched one.

    Latest rather than a merge of all of them: a buyer's facts change, and two
    dossiers a year apart disagree for good reasons. Older rows are kept — the
    research was done, somebody read it — but the screen shows the current one.
    """
    dossier = (
        (
            await session.execute(
                select(ProspectDossier)
                .where(ProspectDossier.tender_id == tender_id)
                .where(ProspectDossier.tenant_id == principal.tenant)
                .order_by(ProspectDossier.created_at.desc())
                .limit(1)
            )
        )
        .scalars()
        .first()
    )
    if dossier is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Aucune recherche prospect sur cet avis."
        )
    return _as_dict(dossier)
