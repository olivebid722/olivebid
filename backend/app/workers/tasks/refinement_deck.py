"""Rewriting a deck field, then re-rendering both of its files.

On the AI worker, like every other model call, and for the same reason: the
API has 768 MB and no business holding a provider connection open while a
model thinks. The caller waits on the result, so it is synchronous from a
browser's point of view and asynchronous from the API's — the pattern the
matching endpoint already uses.

A refusal re-renders nothing. The original text stands, the files on disk are
already correct, and writing them again would change their timestamps for no
reason a reviewer could explain.
"""

from __future__ import annotations

import uuid as uuid_module
from typing import Any

from app.core.logging import get_logger, log_context
from app.db.session import session_scope
from app.workers.celery_app import celery_app
from app.workers.tasks.base import PipelineTask

logger = get_logger(__name__)

__all__ = ["refine_deck_field"]


@celery_app.task(
    base=PipelineTask,
    bind=True,
    name="app.workers.tasks.refinement_deck.refine_deck_field",
    queue="ai",
    max_retries=0,
)
def refine_deck_field(
    self: PipelineTask, document_id: str, field: str, instruction: str
) -> dict[str, Any]:
    from app.core.enums import GeneratedDocumentStatus, TemplateKind
    from app.db.models.document import GeneratedDocument
    from app.db.models.template import DocumentTemplate
    from app.services.deck import render_deck
    from app.services.deck_pdf import DeckPdfError, render_deck_pdf
    from app.services.refine_deck import refine_field
    from app.services.storage import get_storage

    with log_context(document_id=document_id, field=field):
        with session_scope() as session:
            row = session.get(GeneratedDocument, uuid_module.UUID(document_id))
            if row is None:
                return {"status": "missing"}
            if row.kind != TemplateKind.PRESENTATION.value:
                return {"status": "refused", "reason": "Seule une proposition est éditable."}
            if row.status != GeneratedDocumentStatus.DRAFT.value:
                # Approved documents are immutable. Somebody signed that exact
                # wording; editing it afterwards would make the signature a
                # statement about a document that no longer exists.
                return {
                    "status": "refused",
                    "reason": "Document approuvé : il n'est plus modifiable. Régénérez-le.",
                }

            context = dict(row.render_context or {})
            if not context:
                return {
                    "status": "refused",
                    "reason": "Contexte de rendu absent — document généré avant cette fonction.",
                }

            current = str(context.get(field) or "")
            template_id = row.template_id
            storage_key, pdf_key = row.storage_key, row.pdf_storage_key

        outcome = refine_field(
            field=field, current=current, instruction=instruction
        )

        if not outcome.accepted:
            with session_scope() as session:
                row = session.get(GeneratedDocument, uuid_module.UUID(document_id))
                if row is not None:
                    # A refusal is recorded, not swallowed. It is the trail
                    # that makes the feature reviewable.
                    row.refinements = list(row.refinements or []) + [
                        {
                            "champ": field,
                            "instruction": instruction,
                            "avant": current,
                            "apres": None,
                            "accepte": False,
                            "statut": outcome.status,
                            "raison": outcome.reason,
                            "termes_inventes": list(outcome.invented),
                        }
                    ]
            logger.info("refine.rejected", status=outcome.status)
            return {"status": outcome.status, "reason": outcome.reason, "accepted": False}

        context[field] = outcome.text

        with session_scope() as session:
            template = (
                session.get(DocumentTemplate, template_id) if template_id else None
            )
            if template is None:
                return {"status": "refused", "reason": "Gabarit introuvable."}
            template_key = template.storage_key

        storage = get_storage()
        template_bytes = storage.get_bytes(template_key)
        content, _unresolved = render_deck(template_bytes, context)
        storage.put_bytes(
            storage_key,
            content,
            content_type=(
                "application/vnd.openxmlformats-officedocument.presentationml.presentation"
            ),
            metadata={"document-id": document_id},
        )

        pdf_size = None
        if pdf_key:
            try:
                pdf_bytes = render_deck_pdf(context)
            except DeckPdfError as exc:
                logger.warning("refine.pdf_failed", error=str(exc)[:160])
            else:
                storage.put_bytes(
                    pdf_key,
                    pdf_bytes,
                    content_type="application/pdf",
                    metadata={"document-id": document_id},
                )
                pdf_size = len(pdf_bytes)

        with session_scope() as session:
            row = session.get(GeneratedDocument, uuid_module.UUID(document_id))
            if row is None:
                return {"status": "missing"}
            row.render_context = context
            row.size_bytes = len(content)
            if pdf_size is not None:
                row.pdf_size_bytes = pdf_size
            row.refinements = list(row.refinements or []) + [
                {
                    "champ": field,
                    "instruction": instruction,
                    "avant": current,
                    "apres": outcome.text,
                    "accepte": True,
                    "statut": "ok",
                    "raison": "",
                    "termes_inventes": [],
                }
            ]

        logger.info("refine.applied", field=field, chars=len(outcome.text))
        return {
            "status": "ok",
            "accepted": True,
            "field": field,
            "before": current,
            "after": outcome.text,
        }
