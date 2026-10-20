"""Filling a .pptx proposal deck.

The counterpart of :mod:`app.services.templates`, which does the same job for
Word. Everything else about a template — uploaded rather than written,
placeholders discovered at upload and checked against the catalogue, versioned,
watermarked, re-rendered clean on approval — is unchanged. Only the renderer
differs.

**There is no Jinja here, and that is on purpose.** ``docxtpl`` works by
injecting a template engine into the document XML, which is why a .docx
template is executable code and has to be rendered inside a sandbox. A deck
needs none of that: a commercial template holds text, not logic. So this
substitutes ``{{ name }}`` and nothing else — no expressions, no filters, no
attribute access. A template that cannot express a loop also cannot express
``__class__``, and the sandbox that guards the Word path has nothing to guard
here.

**Runs are joined before substitution.** PowerPoint splits a paragraph into
runs wherever formatting, spell-check or an editing session says so, and
``{{ mission_titre }}`` typed in one go routinely arrives as ``{{ mission_``,
``titre``, `` }}``. Reading run by run would find no placeholder at all and
return the template unchanged, which looks exactly like a template nobody
filled in. The paragraph is therefore read whole, substituted, written back
into its first run, and the remaining runs are emptied — which keeps the first
run's formatting for the whole paragraph.

**An unfilled slot has its shape removed.** The deck contract is three
reference blocks and four consultant blocks (see ``_DECK_VARIABLES``). A
dossier with one reference would otherwise print two frames reading
"Référence —" with nothing after them, which a reader takes for a bug rather
than for an absence.
"""

from __future__ import annotations

import io
import re
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)

__all__ = [
    "DeckError",
    "discover_deck_variables",
    "render_deck",
]

#: ``{{ name }}``. Deliberately narrower than Jinja: a bare identifier and
#: nothing else, so a template cannot smuggle in an expression.
_PLACEHOLDER = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")

#: How a `list` variable is joined when it lands in a text frame. A deck has no
#: room for bullets inside a slot, and a comma list reads as prose.
_LIST_SEPARATOR = " · "


class DeckError(Exception):
    """A .pptx that cannot be read or rendered."""


def _load(content: bytes):
    try:
        from pptx import Presentation
    except ImportError as exc:  # pragma: no cover - dependency is declared
        raise DeckError(
            "python-pptx n'est pas installé : la génération de deck est indisponible."
        ) from exc

    try:
        return Presentation(io.BytesIO(content))
    except Exception as exc:
        raise DeckError(f"Fichier .pptx illisible : {str(exc)[:200]}") from exc


def _text_frames(presentation):
    """Every text frame in the deck, including those inside tables.

    Notes pages are deliberately skipped. Speaker notes are where a template
    author writes instructions to themselves — "remplacer par le logo client" —
    and treating those as placeholders would reject a template for words that
    never reach a printed slide.
    """
    for slide in presentation.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                yield shape, shape.text_frame
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    for cell in row.cells:
                        yield shape, cell.text_frame


def discover_deck_variables(content: bytes) -> set[str]:
    """Placeholder names a deck template asks for."""
    presentation = _load(content)
    found: set[str] = set()
    for _shape, frame in _text_frames(presentation):
        for paragraph in frame.paragraphs:
            text = "".join(run.text for run in paragraph.runs)
            found.update(_PLACEHOLDER.findall(text))
    return found


def _stringify(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        return _LIST_SEPARATOR.join(str(item) for item in value if str(item).strip())
    return str(value)


def render_deck(content: bytes, context: dict[str, Any]) -> tuple[bytes, list[str]]:
    """Fill a template. Returns the file and the names that resolved to nothing.

    A missing key renders empty rather than raising, exactly as the Word path
    behaves: a deck with a blank field is a deck somebody can look at and
    question, where a 500 at generation time is a deadline nobody can question.
    The empty names are returned so the caller can report them instead of
    letting the gap pass silently.
    """
    presentation = _load(content)
    empty: set[str] = set()

    for shape, frame in _text_frames(presentation):
        shape_had_placeholder = False
        shape_text_after = []

        for paragraph in frame.paragraphs:
            runs = list(paragraph.runs)
            if not runs:
                continue
            text = "".join(run.text for run in runs)
            names = _PLACEHOLDER.findall(text)
            if not names:
                shape_text_after.append(text)
                continue

            shape_had_placeholder = True
            for name in names:
                if not _stringify(context.get(name)).strip():
                    empty.add(name)

            rendered = _PLACEHOLDER.sub(
                lambda match: _stringify(context.get(match.group(1))), text
            )
            # Written into the first run so the paragraph keeps its formatting;
            # the rest are emptied rather than deleted, because removing runs
            # mid-iteration invalidates the list python-pptx handed us.
            runs[0].text = rendered
            for run in runs[1:]:
                run.text = ""
            shape_text_after.append(rendered)

        # A block that existed only to hold placeholders, and resolved to
        # nothing, is removed rather than left as an empty frame.
        if shape_had_placeholder and not "".join(shape_text_after).strip():
            element = shape._element
            parent = element.getparent()
            if parent is not None:
                parent.remove(element)

    buffer = io.BytesIO()
    presentation.save(buffer)
    logger.info("deck.rendered", empty_fields=len(empty))
    return buffer.getvalue(), sorted(empty)
