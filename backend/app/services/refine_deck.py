"""Rewriting one slide's prose on a human's instruction.

The sales manager reads a draft, decides the second slide is too long or too
timid, types "raccourcis et insiste sur l'urgence", and that paragraph alone
is rewritten. Nothing else on the deck moves.

**Only the prose is editable, and the list is short.** Four fields: the title,
our reading of the need, the approach, and the one-line summary of the team.
What is NOT editable is everything that is *evidence* — the cited references,
their outcomes, the coverage figures, the consultants' names. Those come from
stored records and a computed matrix, and a prompt that could change them
would turn a verifiable document into an editable claim. A commercial team may
rephrase its argument; it may not rephrase its proof.

**The same guard as the CV path, deliberately.** `rejection_reason` already
answers "does this rewrite say anything its source did not?", and asking that
question twice in two implementations is how two answers appear. A rewrite
that introduces a technology, an acronym or a year absent from the source is
refused, the original stands, and the refusal is recorded with the term that
caused it.

**A refusal is not an error.** It is the feature working: the interface shows
what was asked, what came back and why it was declined, and the user rewords
their instruction. Silently accepting an invented claim would be the failure.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)

__all__ = ["EDITABLE_FIELDS", "RefineResult", "refine_field"]

#: What a prompt may touch, and the label the interface shows.
EDITABLE_FIELDS: dict[str, str] = {
    "offre_titre": "Titre de la proposition",
    "comprehension": "Notre lecture du besoin",
    "approche": "Approche proposée",
    "equipe_resume": "L'équipe en une phrase",
}

#: A slide holds what a reader takes in at a glance. Past this the model is
#: writing a paragraph nobody will read from a stage.
_MAX_CHARS = 900

_SYSTEM = """Tu réécris UN paragraphe d'une proposition commerciale, sur \
instruction d'un commercial.

RÈGLES
1. Tu reformules ce qui est déjà écrit. Tu n'ajoutes aucun fait, aucune \
technologie, aucun chiffre, aucune date qui ne soit déjà dans le texte source.
2. Si l'instruction demande d'ajouter une information que le texte ne contient \
pas, réécris sans elle. Mieux vaut un paragraphe fidèle qu'un paragraphe \
flatteur et faux.
3. Réponds UNIQUEMENT par le nouveau texte, sans guillemets, sans préambule, \
sans commentaire."""


@dataclass(slots=True)
class RefineResult:
    """One rewrite attempt."""

    accepted: bool
    text: str
    #: `ok` | `refused` | `unavailable` | `unchanged`
    status: str
    reason: str = ""
    #: Terms the guard found in the rewrite and not in the source.
    invented: tuple[str, ...] = ()
    tokens_in: int = 0
    tokens_out: int = 0


def refine_field(
    *,
    field: str,
    current: str,
    instruction: str,
) -> RefineResult:
    """Rewrite one field. The original stands unless the guard accepts."""
    if field not in EDITABLE_FIELDS:
        return RefineResult(
            accepted=False,
            text=current,
            status="refused",
            reason=(
                f"Le champ « {field} » n'est pas modifiable par prompt. "
                "Seule la prose l'est ; les références citées, leurs résultats "
                "et le taux de couverture viennent d'enregistrements et d'un "
                "calcul, et doivent le rester."
            ),
        )
    if not (current or "").strip():
        return RefineResult(
            accepted=False,
            text=current,
            status="refused",
            reason="Ce champ est vide : il n'y a rien à reformuler.",
        )
    if not (instruction or "").strip():
        return RefineResult(
            accepted=False, text=current, status="refused", reason="Instruction vide."
        )

    from app.services.llm import get_llm

    prompt = (
        f"Texte actuel :\n{current}\n\n"
        f"Instruction du commercial :\n{instruction}\n\n"
        "Réécris le texte en respectant les règles."
    )
    outcome = get_llm().complete(
        system=_SYSTEM,
        user=prompt,
        # `tender`, not `cv`: this prose is about the consultation and the
        # firm, never about a person. It therefore runs under the
        # conservative default scope, which is the point.
        kind="tender",
        max_tokens=600,
    )
    if not outcome.ok or not (outcome.content or "").strip():
        return RefineResult(
            accepted=False,
            text=current,
            status="unavailable",
            reason=(
                "Le modèle est indisponible — le texte d'origine est conservé. "
                f"({outcome.reason or 'sans détail'})"
            ),
        )

    proposal = " ".join(str(outcome.content).split())[:_MAX_CHARS]
    if proposal == " ".join(current.split()):
        return RefineResult(
            accepted=False,
            text=current,
            status="unchanged",
            reason="Le modèle a renvoyé le texte inchangé.",
            tokens_in=outcome.tokens_in or 0,
            tokens_out=outcome.tokens_out or 0,
        )

    from app.services.adaptation import rejection_reason
    from app.services.matching import required_technologies

    # `required_technologies` is a FUNCTION, not a list: the guard calls it on
    # the source and on the proposal and compares. Passing the deck's
    # technology list instead raised `'list' object is not callable` — caught
    # the first time this ran, which is why the guard is probed directly
    # rather than only through a provider that may be rate-limited.
    #
    # `similarity=None`: the lexical nets run, the semantic one does not. They
    # are the ones that matter here — a deck's prose is short, and the
    # invented-term check is deterministic and language-invariant where a
    # similarity floor on two sentences is noise.
    problem, _thin = rejection_reason(
        proposal, current, required_technologies, similarity=None
    )
    if problem is not None:
        invented = tuple(problem) if isinstance(problem, list) else ()
        return RefineResult(
            accepted=False,
            text=current,
            status="refused",
            reason=(
                "Réécriture refusée : elle introduit "
                + ", ".join(invented)
                + " — absent du texte source."
                if invented
                else f"Réécriture refusée ({problem})."
            ),
            invented=invented,
            tokens_in=outcome.tokens_in or 0,
            tokens_out=outcome.tokens_out or 0,
        )

    logger.info("refine.accepted", field=field, before=len(current), after=len(proposal))
    return RefineResult(
        accepted=True,
        text=proposal,
        status="ok",
        tokens_in=outcome.tokens_in or 0,
        tokens_out=outcome.tokens_out or 0,
    )
