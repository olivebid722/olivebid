"""Assembling what a proposal deck says.

A pure function over objects the caller already loaded: no session, no storage,
no model. The router owns the transaction and the recall; this decides what
lands in which slot, which is the part worth testing on its own.

**The slots are filled in priority order and then stop.** Three references and
four consultants, as the catalogue declares. A dossier with six retained
profiles does not get a second slide — it gets the four the template has room
for, and `equipe_resume` says how many there are in total. A deck that silently
drops two people while implying it showed everyone is worse than one that says
"cinq consultants, dont les quatre présentés ci-dessous".

**Nothing here is written by a model.** `comprehension` is the buyer's own
description, trimmed; `approche` is built from what the dossier actually
covers. Both are defensible line by line because both are quotations of
something the platform already holds. Letting a model write them is the natural
next step — the cover letter already shows the shape, refusal included — but
until that guard is in place an unwritten field is better than an unverifiable
paragraph.
"""

from __future__ import annotations

from typing import Any

__all__ = ["MAX_REFERENCES", "MAX_TEAM", "build_deck_context"]

#: The template's grid. Changing either means changing the template too, so
#: they are named here rather than spelled as literals in three places.
MAX_REFERENCES = 3
MAX_TEAM = 4

#: How much of the buyer's description is quoted back. Past this a notice turns
#: into clauses and penalties, and a slide that opens with a penalty schedule
#: has lost the reader before the second line.
_COMPREHENSION_CHARS = 700


def _trim(text: str | None, limit: int) -> str:
    """Cut on a sentence boundary when there is one within reach."""
    if not text:
        return ""
    clean = " ".join(text.split())
    if len(clean) <= limit:
        return clean
    cut = clean[:limit]
    stop = max(cut.rfind(". "), cut.rfind(" ; "), cut.rfind(" — "))
    # Only honour the boundary if it is not so early that the quote becomes a
    # fragment; otherwise an ellipsis is the honest ending.
    if stop > limit * 0.6:
        return cut[: stop + 1]
    return cut.rstrip() + "…"


def _plural(count: int, singular: str, plural: str | None = None) -> str:
    """`1 exigence`, `3 exigences`. On a slide the missing *s* reads as sloppiness."""
    return f"{count} {singular if count <= 1 else (plural or singular + 's')}"


def _approach(technologies: list[str]) -> str:
    """A delivery sentence built from what the dossier can actually support.

    Deliberately modest. The alternative is a paragraph of method boilerplate
    that says nothing a buyer can check, and a reader who has seen three of
    those stops reading the fourth.

    IT NO LONGER NAMES THE SERVICE LINES, and that is a correction rather than
    a simplification. The first version derived them from the recalled
    references, so a deck for a customer-data consultation announced that the
    mission "relève de Data Platform, AI Development et BI & Dashboarding" —
    because the second-best recall, at 0.66, happened to be a chatbot project.
    A line inferred from what we happened to retrieve describes our library,
    not the mission, and a buyer reads it as a claim about theirs.
    """
    parts: list[str] = []
    if technologies:
        parts.append(
            "Les technologies attestées dans notre équipe pour cette consultation sont "
            + ", ".join(technologies[:8])
            + "."
        )
    if not parts:
        return ""
    parts.append(
        "Le détail du phasage et des livrables est précisé dans le mémoire technique."
    )
    return " ".join(parts)


def _montant(valeur: Any, devise: str) -> str:
    """Un montant formaté à la française, ou rien du tout."""
    if valeur in (None, ""):
        return ""
    try:
        entier = int(round(float(valeur)))
    except (TypeError, ValueError):
        return ""
    return f"{entier:,}".replace(",", "\u202f") + f" {devise or 'EUR'}"


def build_budget(tender: Any, team_size: int) -> dict[str, str]:
    """Le bloc budgétaire : des enregistrements, et une division.

    La plateforme ne connaît pas la durée d'une mission — elle n'est écrite
    nulle part sous une forme exploitable — donc elle **ne propose aucun
    montant**. Elle retourne le calcul : l'enveloppe annoncée par l'acheteur,
    divisée par le tarif journalier de référence, donne le nombre de
    jours·homme que cette enveloppe finance. Les deux termes sont des données,
    le résultat en découle, et rien n'est affirmé sur le prix que nous
    proposerons.

    C'est volontairement moins qu'un chiffrage. Un chiffrage engage, et la
    plateforme n'a pas de quoi en produire un honnête ; le mémoire financier
    reste écrit par un humain.
    """
    from app.core.config import load_yaml_config

    try:
        grille = load_yaml_config("pricing")
    except Exception:
        grille = {}

    tarif = grille.get("average_daily_rate")
    devise = getattr(tender, "currency", None) or grille.get("currency") or "EUR"
    annonce = getattr(tender, "estimated_budget", None)

    bloc = {
        "budget_annonce": _montant(annonce, devise),
        "budget_tarif": _montant(tarif, devise) + " / jour" if tarif else "",
        "budget_base": str(grille.get("basis_label") or ""),
        "budget_equipe": (
            f"{team_size} consultant{'s' if team_size > 1 else ''} retenu"
            f"{'s' if team_size > 1 else ''}"
            if team_size
            else ""
        ),
        "budget_charge": "",
        "budget_note": "",
    }

    if annonce and tarif:
        try:
            jours = int(round(float(annonce) / float(tarif)))
        except (TypeError, ValueError, ZeroDivisionError):
            jours = 0
        if jours > 0:
            bloc["budget_charge"] = f"≈ {jours:,}".replace(",", "\u202f") + " jours·homme"
            bloc["budget_note"] = (
                "Lecture de l'enveloppe annoncée par l'acheteur au tarif de "
                "référence. Ce n'est pas une offre de prix : le chiffrage est "
                "établi dans le mémoire financier."
            )
    elif not annonce:
        bloc["budget_note"] = (
            "L'acheteur n'a pas publié de montant estimé pour cette "
            "consultation."
        )

    return bloc


def build_deck_context(
    *,
    shortlist: Any,
    tender: Any,
    references: list[dict[str, Any]],
    team: list[dict[str, Any]],
    matrix: Any,
    watermark: str,
    generated_on: str,
) -> tuple[dict[str, Any], list[str]]:
    """The render context, and the slots left unfilled.

    `references` and `team` are already ordered by the caller — by recall score
    and by ranking respectively. The empty-slot list is returned rather than
    inferred later so the stored document can report "deux blocs de référence
    sur trois" instead of leaving the gap to be discovered by whoever opens the
    file.
    """
    title = getattr(tender, "title", None) or shortlist.tender_title or "Consultation"
    reference_code = getattr(tender, "reference", None) or ""

    technologies: list[str] = []
    for member in team:
        for techno in member.get("atouts") or ():
            if techno not in technologies:
                technologies.append(techno)

    context: dict[str, Any] = {
        "offre_titre": f"Proposition commerciale — {title}",
        "mission_titre": title,
        "mission_acheteur": getattr(tender, "buyer", None) or "",
        "mission_reference": reference_code,
        "mission_pays": getattr(tender, "country", None) or "",
        "mission_echeance": (
            tender.deadline.strftime("%d/%m/%Y")
            if tender is not None and getattr(tender, "deadline", None)
            else ""
        ),
        "genere_le": generated_on,
        "filigrane": watermark,
        "comprehension": _trim(
            getattr(tender, "description", None) or "", _COMPREHENSION_CHARS
        ),
        "approche": _approach(technologies),
        "technologies_cles": technologies[:8],
        # `taux` is already a whole percentage, computed over assessable rows
        # only — the denominator the matrix is careful about.
        "taux_couverture": f"{matrix.taux} %",
        # The whole phrase, not the number: the template cannot agree a plural
        # because it holds no logic, so "3 exigences couvertes" is built here or
        # the slide says "1 exigence exigences couvertes".
        "couvertes": _plural(matrix.couvertes, "exigence couverte", "exigences couvertes"),
        "non_couvertes": _plural(
            matrix.non_couvertes, "exigence non couverte", "exigences non couvertes"
        ),
    }

    # The team sentence counts everyone, even the ones the grid cannot show.
    shown = min(len(team), MAX_TEAM)
    if len(team) > MAX_TEAM:
        context["equipe_resume"] = (
            f"{len(team)} consultants retenus, dont les {shown} présentés ci-dessous."
        )
    elif team:
        context["equipe_resume"] = (
            f"{len(team)} consultant{'s' if len(team) > 1 else ''} retenu"
            f"{'s' if len(team) > 1 else ''} pour cette consultation."
        )
    else:
        context["equipe_resume"] = ""

    empty: list[str] = []

    for index in range(1, MAX_REFERENCES + 1):
        ref = references[index - 1] if index <= len(references) else None
        context[f"ref{index}_titre"] = (ref or {}).get("title") or ""
        context[f"ref{index}_client"] = (ref or {}).get("client_label") or ""
        context[f"ref{index}_resultat"] = (ref or {}).get("outcome") or ""
        context[f"ref{index}_technos"] = (ref or {}).get("technologies") or []
        if ref is None:
            empty.append(f"bloc référence {index}")

    for index in range(1, MAX_TEAM + 1):
        member = team[index - 1] if index <= len(team) else None
        context[f"membre{index}_nom"] = (member or {}).get("nom") or ""
        context[f"membre{index}_poste"] = (member or {}).get("poste") or ""
        context[f"membre{index}_atouts"] = (member or {}).get("atouts") or []
        if member is None:
            empty.append(f"bloc consultant {index}")
        elif not context[f"membre{index}_nom"]:
            # Le consultant est bien retenu, mais la plateforme n'a pas su
            # lire son nom dans le CV. Le distinguer d'un bloc absent : l'un
            # se remplit en retenant un profil de plus, l'autre en corrigeant
            # un CV illisible.
            empty.append(f"nom du consultant {index}")

    context.update(build_budget(tender, len(team)))
    if not context["budget_annonce"]:
        empty.append("enveloppe annoncée")

    if not context["approche"]:
        empty.append("approche")
    if not context["comprehension"]:
        empty.append("compréhension du besoin")

    return context, empty
