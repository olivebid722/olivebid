"""Recalling past projects for a consultation — on the AI worker, not the API.

This exists for one measured reason. The first version called
``recall_references`` directly from the request handler, in a worker thread.
It worked, and it brought the API container to **765.8 MiB against a 768 MiB
limit**: the encoder is 470 MB resident, and loading it into the web process
put it three megabytes from the OOM killer.

That is precisely the arrangement the worker split exists to prevent. Services
are grouped by resource profile — slow network for scraping, CPU for the
pipeline, memory for AI — so the model is loaded once, in the one container
sized for it. An endpoint that quietly loads it somewhere else does not just
spend memory; it makes the limits on every other service meaningless.

So the API asks, and this answers. The round trip through Redis costs
milliseconds against a search that takes tens.
"""

from __future__ import annotations

import uuid as uuid_module
from typing import Any

from app.core.config import get_settings
from app.core.logging import get_logger, log_context
from app.db.models.tender import Tender
from app.db.session import session_scope
from app.workers.celery_app import celery_app
from app.workers.tasks.base import PipelineTask

logger = get_logger(__name__)

__all__ = ["recall_tender_references", "research_tender_prospect"]

#: How much of a consultation's extracted text is used as the query. The same
#: ceiling the scorer applies: beyond a few thousand characters a notice is
#: boilerplate — clauses, penalties, signature blocks — and feeding it in
#: dilutes the part that describes the work.
_MAX_QUERY_CHARS = 4000


@celery_app.task(
    base=PipelineTask,
    bind=True,
    name="app.workers.tasks.knowledge.recall_tender_references",
    queue="ai",
    max_retries=1,
)
def recall_tender_references(
    self: PipelineTask, tender_id: str, tenant: str, limit: int = 3
) -> dict[str, Any]:
    """Past projects comparable to one consultation.

    Returns the hits as plain dictionaries; the caller rehydrates them from the
    database, because the index holds what was true when it was written and a
    reference edited since would otherwise be quoted with its old outcome.
    """
    from app.services.knowledge import recall_references

    with log_context(tender_id=tender_id):
        with session_scope() as session:
            row = (
                session.query(Tender.title, Tender.description, Tender.extracted_text)
                .filter(Tender.id == uuid_module.UUID(tender_id))
                .first()
            )
            if row is None:
                return {"tender_id": tender_id, "status": "missing", "hits": []}
            title, description, extracted = row

        query = "\n".join(
            part
            for part in (title, description, (extracted or "")[:_MAX_QUERY_CHARS])
            if part
        )
        hits = recall_references(query, tenant=tenant, limit=limit)
        return {
            "tender_id": tender_id,
            "status": "ok",
            "hits": [
                {
                    "reference_id": hit.reference_id,
                    "score": hit.score,
                    "passage": hit.text,
                }
                for hit in hits
            ],
        }


@celery_app.task(
    base=PipelineTask,
    bind=True,
    name="app.workers.tasks.knowledge.research_tender_prospect",
    queue="ai",
    max_retries=0,
)
def research_tender_prospect(self: PipelineTask, dossier_id: str) -> dict[str, Any]:
    """Run the agent for one buyer and store what it found.

    **No retry, deliberately.** Celery's `max_retries=0` is not laziness: a
    failed run has already spent model calls and web requests, and retrying it
    automatically doubles that cost for a condition — an exhausted quota, a
    blocked search provider — that a second immediate attempt will not fix.
    The row records the failure and a human decides whether to relaunch.

    The dossier row exists before this starts, in `pending`. A task that
    created its own row would leave nothing behind when the worker is down,
    and the interface would have no way to say "launched, still running".
    """
    from app.db.models.prospect import ProspectDossier
    from app.services.agent import research_prospect

    with log_context(dossier_id=dossier_id):
        with session_scope() as session:
            row = session.get(ProspectDossier, uuid_module.UUID(dossier_id))
            if row is None:
                return {"dossier_id": dossier_id, "status": "missing"}
            buyer, subject = row.buyer, row.subject or ""
            tenant = row.tenant_id

        # Resolved here, where a session exists. A key the organisation
        # pasted into the interface beats the one the operator put in the
        # environment, and neither is the agent module's business.
        from app.services.credentials import resolve_provider

        with session_scope() as session:
            model_override = resolve_provider("agent", tenant=tenant, session=session)
            search_override = resolve_provider("search", tenant=tenant, session=session)

        outcome = research_prospect(
            buyer=buyer,
            subject=subject,
            model_override=model_override if model_override.source == "credential" else None,
            search_override=search_override if search_override.source == "credential" else None,
        )

        # `empty` is not `failed`. The agent ran, spent its budget and found
        # nothing it could attribute to this buyer — a result, and a different
        # one from an unreachable provider.
        if outcome.stop_reason == "failed":
            status = "failed"
        elif outcome.facts:
            status = "ok"
        else:
            status = "empty"

        with session_scope() as session:
            row = session.get(ProspectDossier, uuid_module.UUID(dossier_id))
            if row is None:
                return {"dossier_id": dossier_id, "status": "missing"}
            row.status = status
            row.facts = outcome.facts
            row.trace = [
                {
                    "outil": call.tool,
                    "arguments": call.arguments,
                    "caracteres": call.result_chars,
                    "ok": call.ok,
                    "detail": call.detail,
                }
                for call in outcome.trace
            ]
            row.entity_confirmed = outcome.entity_confirmed
            row.stop_reason = outcome.stop_reason
            row.protocol = outcome.protocol
            row.iterations = outcome.iterations
            row.tokens_in = outcome.tokens_in
            row.tokens_out = outcome.tokens_out
            row.model = outcome.model
            row.search_provider = get_settings().agent.search_provider
            row.error = outcome.error or None

        logger.info(
            "agent.dossier_stored",
            status=status,
            facts=len(outcome.facts),
            tools=len(outcome.trace),
            confirmed=outcome.entity_confirmed,
            tokens=outcome.tokens_total,
        )
        return {
            "dossier_id": dossier_id,
            "status": status,
            "facts": len(outcome.facts),
            "entity_confirmed": outcome.entity_confirmed,
        }
