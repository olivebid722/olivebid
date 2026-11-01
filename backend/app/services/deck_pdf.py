"""The proposal deck as a PDF.

**A second renderer, not a conversion.** Turning the .pptx into a PDF would
have meant LibreOffice headless — about 400 MB in the image for one output
format, on a connection where that is a forty-minute download. This renders
from the *same context dictionary* the .pptx renderer reads, so the two say
the same thing by construction rather than by a conversion step that can
drift. It also means the PDF does not inherit the template's layout: a buyer's
uploaded .pptx changes the slides, not this.

**That asymmetry is worth stating plainly.** The .pptx is the artefact a sales
manager edits and presents; the PDF is the one they attach to an email. The
first must match the client's template, the second must be readable and
unmodifiable. They answer to different requirements, so rendering them
separately is honest rather than lazy.

**Text is sanitised to cp1252.** fpdf2's built-in fonts cover that encoding,
which includes every accent French needs. The handful of typographic
characters outside it — the middle dot used as a list separator, a few dashes
— are transliterated rather than dropped, because a missing glyph in a
submitted document reads as a bug.
"""

from __future__ import annotations

import io
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)

__all__ = ["DeckPdfError", "render_deck_pdf"]

#: 16:9 in millimetres, to match the .pptx rather than default to A4. A
#: proposal read on a laptop beside the deck should be the same shape as it.
_WIDTH_MM = 297.0
_HEIGHT_MM = 167.0
_MARGIN = 18.0

_INK = (20, 36, 59)
_MUTED = (90, 107, 133)
_ACCENT = (14, 140, 122)

#: Characters outside cp1252, and what to put instead.
_TRANSLITERATE = {
    "·": "-",      # ·  middle dot, our list separator
    "•": "-",      # •
    "–": "-",      # –
    "—": "-",      # —
    "‘": "'", "’": "'",
    "“": '"', "”": '"',
    "…": "...",
    " ": " ",
    " ": " ",
    "→": "->",
}


class DeckPdfError(Exception):
    """The PDF could not be produced."""


def _clean(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        text = " - ".join(str(item) for item in value if str(item).strip())
    else:
        text = str(value)
    for bad, good in _TRANSLITERATE.items():
        text = text.replace(bad, good)
    # Anything still outside the encoding is dropped rather than raising: a
    # proposal missing one glyph beats a proposal that failed to generate.
    return text.encode("cp1252", "ignore").decode("cp1252")


class _Deck:
    """A thin layer over fpdf, so the slide functions read like a layout."""

    def __init__(self) -> None:
        from fpdf import FPDF

        # `orientation="P"` avec un format déjà en paysage, et non l'inverse :
        # fpdf2 **permute** les deux valeurs du tuple quand l'orientation est
        # "L". Passer (297, 167) en "L" produisait donc une page de
        # 167 × 297 — un portrait — pendant que toutes les fonctions de mise
        # en page ci-dessous écrivent sur 297 mm de large. Le tiers droit de
        # chaque diapositive, titres compris, tombait hors de la feuille.
        #
        # Le commentaire en tête de ce fichier annonçait « 16:9 » et personne
        # n'avait ouvert le PDF.
        self.pdf = FPDF(orientation="P", unit="mm", format=(_WIDTH_MM, _HEIGHT_MM))
        self.pdf.set_auto_page_break(False)
        self.pdf.set_margins(_MARGIN, _MARGIN, _MARGIN)

    def slide(self, watermark: str) -> None:
        self.pdf.add_page()
        if watermark.strip():
            # On every page, not just the cover. Somebody prints page four and
            # passes it round; the sheet has to say for itself that it is a
            # draft.
            self.pdf.set_xy(_MARGIN, _HEIGHT_MM - 12)
            self.pdf.set_font("Helvetica", "", 7)
            self.pdf.set_text_color(*_MUTED)
            self.pdf.cell(0, 5, _clean(watermark))

    def text(self, value, *, y, size, bold=False, colour=_INK, x=_MARGIN, width=None):
        text = _clean(value)
        if not text.strip():
            return y
        self.pdf.set_xy(x, y)
        self.pdf.set_font("Helvetica", "B" if bold else "", size)
        self.pdf.set_text_color(*colour)
        self.pdf.multi_cell(width or (_WIDTH_MM - 2 * _MARGIN), size * 0.42, text)
        return self.pdf.get_y() + 2

    def rule(self, y: float) -> float:
        self.pdf.set_draw_color(*_ACCENT)
        self.pdf.set_line_width(1.1)
        self.pdf.line(_MARGIN, y, _MARGIN + 18, y)
        return y + 6

    def heading(self, title: str) -> float:
        y = self.text(title, y=16, size=20, bold=True)
        return self.rule(y + 1)

    def output(self) -> bytes:
        buffer = io.BytesIO()
        self.pdf.output(buffer)
        return buffer.getvalue()


def _column_x(index: int, columns: int) -> tuple[float, float]:
    usable = _WIDTH_MM - 2 * _MARGIN
    gap = 6.0
    width = (usable - gap * (columns - 1)) / columns
    return _MARGIN + (width + gap) * index, width


def render_deck_pdf(context: dict[str, Any]) -> bytes:
    """The same seven slides, as a PDF."""
    try:
        deck = _Deck()
    except ImportError as exc:  # pragma: no cover - declared dependency
        raise DeckPdfError("fpdf2 n'est pas installé : l'export PDF est indisponible.") from exc

    mark = str(context.get("filigrane") or "")

    # 1 — cover
    deck.slide(mark)
    y = deck.text(context.get("offre_titre"), y=52, size=26, bold=True)
    y = deck.rule(y + 2)
    y = deck.text(context.get("mission_acheteur"), y=y + 2, size=13, colour=_MUTED)
    deck.text(
        f"Consultation {_clean(context.get('mission_reference'))} - "
        f"echeance {_clean(context.get('mission_echeance'))}",
        y=y, size=10, colour=_MUTED,
    )

    # 2 — understanding
    deck.slide(mark)
    y = deck.heading("Notre lecture du besoin")
    y = deck.text(context.get("mission_titre"), y=y, size=11, bold=True, colour=_MUTED)
    deck.text(context.get("comprehension"), y=y + 2, size=11)

    # 3 — comparable missions
    deck.slide(mark)
    top = deck.heading("Des missions comparables, deja livrees")
    for index in (1, 2, 3):
        title = context.get(f"ref{index}_titre")
        if not _clean(title).strip():
            continue
        x, width = _column_x(index - 1, 3)
        y = deck.text(title, y=top, size=10, bold=True, x=x, width=width)
        y = deck.text(
            context.get(f"ref{index}_client"), y=y, size=8, colour=_ACCENT, x=x, width=width
        )
        y = deck.text(
            context.get(f"ref{index}_resultat"), y=y, size=8, colour=_MUTED, x=x, width=width
        )
        deck.text(
            context.get(f"ref{index}_technos"), y=y, size=7, colour=_MUTED, x=x, width=width
        )

    # 4 — the team
    deck.slide(mark)
    y = deck.heading("L'equipe proposee")
    top = deck.text(context.get("equipe_resume"), y=y, size=10, colour=_MUTED) + 2
    for index in (1, 2, 3, 4):
        name = context.get(f"membre{index}_nom")
        if not _clean(name).strip():
            continue
        x, width = _column_x(index - 1, 4)
        row = deck.text(name, y=top, size=10, bold=True, x=x, width=width)
        row = deck.text(
            context.get(f"membre{index}_poste"), y=row, size=8, colour=_ACCENT, x=x, width=width
        )
        deck.text(
            context.get(f"membre{index}_atouts"), y=row, size=7, colour=_MUTED, x=x, width=width
        )

    # 5 — approach
    deck.slide(mark)
    y = deck.heading("Comment nous procederions")
    y = deck.text(context.get("approche"), y=y, size=11)
    deck.text(
        f"Technologies cles : {_clean(context.get('technologies_cles'))}",
        y=y + 2, size=9, colour=_MUTED,
    )

    # 6 — coverage
    deck.slide(mark)
    y = deck.heading("Couverture des exigences")
    deck.text(context.get("taux_couverture"), y=y + 4, size=36, bold=True, colour=_ACCENT,
              width=70)
    deck.text("des exigences evaluables sont couvertes", y=y + 24, size=9, colour=_MUTED,
              width=70)
    right, right_width = _column_x(1, 2)
    row = deck.text(context.get("couvertes"), y=y + 6, size=12, x=right, width=right_width)
    row = deck.text(context.get("non_couvertes"), y=row, size=12, x=right, width=right_width)
    deck.text(
        "Les exigences qui ne peuvent etre evaluees depuis nos references - methode, prix, "
        "engagement de presence - sont exclues de ce calcul et traitees dans le memoire "
        "technique.",
        y=row + 2, size=8, colour=_MUTED, x=right, width=right_width,
    )

    # 7 — enveloppe
    deck.slide(mark)
    y = deck.heading("Enveloppe et dimensionnement")
    deck.text(context.get("budget_annonce"), y=y + 4, size=28, bold=True,
              colour=_ACCENT, width=78)
    deck.text("annonces par l'acheteur pour cette consultation", y=y + 22, size=9,
              colour=_MUTED, width=78)
    right, right_width = _column_x(1, 2)
    row = deck.text(context.get("budget_charge"), y=y + 4, size=14, bold=True,
                    x=right, width=right_width)
    base = _clean(context.get("budget_base"))
    row = deck.text(
        f"que cette enveloppe finance, au {base}" if base else "",
        y=row, size=9, colour=_MUTED, x=right, width=right_width,
    )
    row = deck.text(context.get("budget_tarif"), y=row + 2, size=11, x=right,
                    width=right_width)
    row = deck.text(context.get("budget_equipe"), y=row, size=11, x=right,
                    width=right_width)
    deck.text(context.get("budget_note"), y=max(row, y + 46), size=8, colour=_MUTED)

    # 8 — closing
    deck.slide(mark)
    y = deck.heading("Pour donner suite")
    y = deck.text(
        "Nous restons a votre disposition pour presenter cette proposition et repondre a "
        "toute question sur les missions citees.",
        y=y, size=11,
    )
    deck.text(
        f"{_clean(context.get('mission_acheteur'))} - "
        f"{_clean(context.get('mission_reference'))}",
        y=y + 2, size=9, colour=_MUTED,
    )

    content = deck.output()
    logger.info("deck.pdf_rendered", bytes=len(content))
    return content
