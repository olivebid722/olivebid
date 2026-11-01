"""Build the default commercial proposal deck.

Seven slides, generated from this file rather than committed as a binary, for
the same reason as the Word templates: a .pptx in git is an opaque blob, and
nobody reviewing a change can tell whether a placeholder was renamed or a slide
dropped. Here the layout is the diff.

**This is a scaffold, not a brand template.** The colours below are a sober
default, not OliveSoft's charter — nobody has handed us their brand kit. That
is exactly the case the upload path exists for: the day a real template
arrives, it is dropped in, its placeholders are checked against the catalogue,
and it supersedes this one without a line of code changing. Nothing here is
load-bearing.

**The slide order is the argument, and it is not the one the Word dossier
makes.** A funder's CV pack leads with the people. A commercial proposal leads
with evidence: we understood the need, here are comparable missions we
delivered, here is the team, here is how we would run it, here is what we
cover. The references slide sits third on purpose — it is the slide that
answers the only question a buyer has before any other, *have you done this
before?*

Run from ``backend/``::

    python scripts/build_deck_template.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Pt

DEFAULT_OUT = Path("config/templates/proposition_commerciale.pptx")

#: 16:9. A deck opened on a laptop in a meeting room, not printed.
SLIDE_W = Emu(12192000)
SLIDE_H = Emu(6858000)

INK = RGBColor(0x14, 0x24, 0x3B)
MUTED = RGBColor(0x5A, 0x6B, 0x85)
ACCENT = RGBColor(0x0E, 0x8C, 0x7A)
PAPER = RGBColor(0xFF, 0xFF, 0xFF)

MARGIN = Emu(685800)          # 0.75 in
CONTENT_W = SLIDE_W - 2 * MARGIN


def _blank(presentation):
    """A slide with nothing on it. Every element is placed explicitly.

    Using the built-in layouts would inherit placeholder shapes whose text we
    do not control, and a placeholder we did not write is one the variable
    check cannot account for.
    """
    return presentation.slides.add_slide(presentation.slide_layouts[6])


def _text(slide, text, *, left, top, width, height, size, color=INK, bold=False):
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = True
    paragraph = frame.paragraphs[0]
    run = paragraph.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = "Calibri"
    return box


def _rule(slide, top):
    """A thin accent bar. Decoration, but it is what makes a slide read as
    designed rather than as a text dump — and it carries no placeholder, so it
    never interferes with the variable check."""
    from pptx.enum.shapes import MSO_SHAPE

    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, MARGIN, top, Emu(685800), Emu(45720))
    bar.fill.solid()
    bar.fill.fore_color.rgb = ACCENT
    bar.line.fill.background()
    bar.shadow.inherit = False


def _heading(slide, text):
    _text(slide, text, left=MARGIN, top=Emu(548640), width=CONTENT_W,
          height=Emu(685800), size=30, bold=True)
    _rule(slide, Emu(1280160))


def _footer(slide):
    """The watermark goes on every slide, not just the cover.

    A reader prints slide four, hands it round, and the sheet has to say for
    itself that it is a draft. Carrying the mention only on the cover is how a
    pending document gets quoted as a final one.
    """
    _text(slide, "{{ filigrane }}", left=MARGIN, top=Emu(6126480), width=CONTENT_W,
          height=Emu(365760), size=10, color=MUTED)


def _cover(presentation):
    slide = _blank(presentation)
    _text(slide, "{{ offre_titre }}", left=MARGIN, top=Emu(2103120), width=CONTENT_W,
          height=Emu(1371600), size=40, bold=True)
    _rule(slide, Emu(3657600))
    _text(slide, "{{ mission_acheteur }}", left=MARGIN, top=Emu(3931920),
          width=CONTENT_W, height=Emu(457200), size=18, color=MUTED)
    _text(slide, "Consultation {{ mission_reference }} · échéance {{ mission_echeance }}",
          left=MARGIN, top=Emu(4389120), width=CONTENT_W, height=Emu(457200),
          size=14, color=MUTED)
    _text(slide, "Proposition établie le {{ genere_le }}", left=MARGIN,
          top=Emu(4846320), width=CONTENT_W, height=Emu(457200), size=12, color=MUTED)
    _footer(slide)


def _understanding(presentation):
    slide = _blank(presentation)
    _heading(slide, "Notre lecture du besoin")
    _text(slide, "{{ mission_titre }}", left=MARGIN, top=Emu(1645920), width=CONTENT_W,
          height=Emu(548640), size=16, bold=True, color=MUTED)
    _text(slide, "{{ comprehension }}", left=MARGIN, top=Emu(2377440), width=CONTENT_W,
          height=Emu(2286000), size=18)
    _footer(slide)


def _references(presentation):
    """Three blocks, filled in recall order.

    Indexed rather than looped: python-pptx has no stable way to duplicate a
    slide, and a fixed grid is how commercial templates are built anyway. A
    block whose placeholders resolve to nothing has its shapes removed by the
    renderer, so a dossier with one comparable mission shows one block.
    """
    slide = _blank(presentation)
    _heading(slide, "Des missions comparables, déjà livrées")

    column = Emu(3429000)
    gap = Emu(228600)
    for index in (1, 2, 3):
        left = MARGIN + (column + gap) * (index - 1)
        _text(slide, f"{{{{ ref{index}_titre }}}}", left=left, top=Emu(1828800),
              width=column, height=Emu(914400), size=15, bold=True)
        _text(slide, f"{{{{ ref{index}_client }}}}", left=left, top=Emu(2834640),
              width=column, height=Emu(548640), size=12, color=ACCENT)
        _text(slide, f"{{{{ ref{index}_resultat }}}}", left=left, top=Emu(3474720),
              width=column, height=Emu(1600200), size=12, color=MUTED)
        _text(slide, f"{{{{ ref{index}_technos }}}}", left=left, top=Emu(5120640),
              width=column, height=Emu(731520), size=11, color=MUTED)
    _footer(slide)


def _team(presentation):
    slide = _blank(presentation)
    _heading(slide, "L'équipe proposée")
    _text(slide, "{{ equipe_resume }}", left=MARGIN, top=Emu(1645920), width=CONTENT_W,
          height=Emu(548640), size=15, color=MUTED)

    column = Emu(2514600)
    gap = Emu(182880)
    for index in (1, 2, 3, 4):
        left = MARGIN + (column + gap) * (index - 1)
        _text(slide, f"{{{{ membre{index}_nom }}}}", left=left, top=Emu(2468880),
              width=column, height=Emu(548640), size=15, bold=True)
        _text(slide, f"{{{{ membre{index}_poste }}}}", left=left, top=Emu(3017520),
              width=column, height=Emu(640080), size=12, color=ACCENT)
        _text(slide, f"{{{{ membre{index}_atouts }}}}", left=left, top=Emu(3749040),
              width=column, height=Emu(1737360), size=11, color=MUTED)
    _footer(slide)


def _approach(presentation):
    slide = _blank(presentation)
    _heading(slide, "Comment nous procéderions")
    _text(slide, "{{ approche }}", left=MARGIN, top=Emu(1828800), width=CONTENT_W,
          height=Emu(2743200), size=16)
    _text(slide, "Technologies clés : {{ technologies_cles }}", left=MARGIN,
          top=Emu(4754880), width=CONTENT_W, height=Emu(548640), size=13, color=MUTED)
    _footer(slide)


def _coverage(presentation):
    """The compliance figure, with its denominator in plain sight.

    Printing "78 %" alone invites the reader to assume the rest was judged and
    found wanting. The two counts beside it say what the percentage is a
    percentage *of*, which is the same honesty the matrix enforces internally.
    """
    slide = _blank(presentation)
    _heading(slide, "Couverture des exigences")
    _text(slide, "{{ taux_couverture }}", left=MARGIN, top=Emu(1920240),
          width=Emu(3429000), height=Emu(1371600), size=54, bold=True, color=ACCENT)
    _text(slide, "des exigences évaluables sont couvertes", left=MARGIN,
          top=Emu(3291840), width=Emu(3429000), height=Emu(548640), size=13, color=MUTED)
    _text(slide, "{{ couvertes }}", left=Emu(4572000),
          top=Emu(2103120), width=Emu(3429000), height=Emu(548640), size=16)
    _text(slide, "{{ non_couvertes }}", left=Emu(4572000),
          top=Emu(2651760), width=Emu(3429000), height=Emu(548640), size=16)
    _text(slide,
          "Les exigences qui ne peuvent être évaluées depuis nos références — méthode, "
          "prix, engagement de présence — sont exclues de ce calcul et traitées dans le "
          "mémoire technique.",
          left=Emu(4572000), top=Emu(3474720), width=Emu(6400800), height=Emu(1097280),
          size=11, color=MUTED)
    _footer(slide)


def _budget(presentation):
    """L'enveloppe, et ce qu'elle finance.

    Trois valeurs, trois origines, toutes lisibles : le montant annoncé vient
    de l'avis, le tarif de `config/pricing.yaml`, la charge est leur quotient.
    Aucune n'est produite par un modèle — un prix inventé dans une proposition
    engage l'entreprise, et c'est la seule chose que ce produit ne doit jamais
    faire.

    La mention du bas est rendue à l'identique du contexte, et elle dit que
    ceci n'est pas une offre de prix. Une estimation lue comme un devis coûte
    plus cher que pas d'estimation du tout.
    """
    slide = _blank(presentation)
    _heading(slide, "Enveloppe et dimensionnement")

    _text(slide, "{{ budget_annonce }}", left=MARGIN, top=Emu(1920240),
          width=Emu(4114800), height=Emu(1097280), size=40, bold=True, color=ACCENT)
    _text(slide, "annoncés par l'acheteur pour cette consultation", left=MARGIN,
          top=Emu(3017520), width=Emu(4114800), height=Emu(731520), size=13,
          color=MUTED)

    right = Emu(5257800)
    _text(slide, "{{ budget_charge }}", left=right, top=Emu(1920240),
          width=Emu(5715000), height=Emu(640080), size=20, bold=True)
    _text(slide, "que cette enveloppe finance, au {{ budget_base }}",
          left=right, top=Emu(2560320), width=Emu(5715000), height=Emu(731520),
          size=12, color=MUTED)
    _text(slide, "{{ budget_tarif }}", left=right, top=Emu(3383280),
          width=Emu(5715000), height=Emu(548640), size=15)
    _text(slide, "{{ budget_equipe }}", left=right, top=Emu(3931920),
          width=Emu(5715000), height=Emu(548640), size=15)

    _text(slide, "{{ budget_note }}", left=MARGIN, top=Emu(4937760),
          width=CONTENT_W, height=Emu(914400), size=11, color=MUTED)
    _footer(slide)


def _closing(presentation):
    slide = _blank(presentation)
    _heading(slide, "Pour donner suite")
    _text(slide,
          "Nous restons à votre disposition pour présenter cette proposition et "
          "répondre à toute question sur les missions citées.",
          left=MARGIN, top=Emu(1920240), width=CONTENT_W, height=Emu(1097280), size=16)
    _text(slide, "{{ mission_acheteur }} · {{ mission_reference }}", left=MARGIN,
          top=Emu(3200400), width=CONTENT_W, height=Emu(548640), size=13, color=MUTED)
    _footer(slide)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    presentation = Presentation()
    presentation.slide_width = SLIDE_W
    presentation.slide_height = SLIDE_H

    _cover(presentation)
    _understanding(presentation)
    _references(presentation)
    _team(presentation)
    _approach(presentation)
    _coverage(presentation)
    _budget(presentation)
    _closing(presentation)

    out: Path = args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    presentation.save(str(out))

    from app.services.deck import discover_deck_variables
    from app.services.templates import check_variables

    found = discover_deck_variables(out.read_bytes())
    unknown, unavailable = check_variables(found, kind="presentation")
    print(f"écrit      {out} ({out.stat().st_size:,} octets)")
    print(f"diapos     {len(presentation.slides.__iter__.__self__._sldIdLst)}")
    print(f"variables  {', '.join(sorted(found))}")
    if unknown:
        print(f"INCONNUES  {', '.join(sorted(unknown))}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
