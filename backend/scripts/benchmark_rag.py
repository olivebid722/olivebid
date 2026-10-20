"""Measure CV retrieval against an annotated gold set.

Answers the question "is the semantic search any good" with numbers that can be
compared across changes, rather than with an opinion about a ranking somebody
looked at once.

**What is measured.** For each consultation, the retrieval returns CVs ranked by
similarity. A CV scores as relevant if the gold set says so. From that:

    P@k      of the k profiles returned, how many should have been
    R@k      of the profiles that should have been returned, how many were
    MRR      1 / rank of the first relevant profile — how far a reader scrolls
    nDCG@k   like P@k, but a relevant profile at rank 1 counts more than at 5

**The ablation.** Everything is re-chunked and re-encoded in memory at each
configuration, so a run compares retrieval *functions* rather than whatever
happens to be in Qdrant. No re-indexing, no ordering effects, and the numbers
are reproducible from the database alone.

**What this gold set is, and is not.** It is built from the corpus design: each
seed CV was written for a service line, each seed consultation targets one, and
a pair is relevant when the lines meet. That makes it honest for comparing two
configurations of the same system — the labels do not move between runs — and
weak as an absolute verdict, because the same intent produced both the corpus
and the labels. An absolute number would need consultations and CVs the author
of the matcher never saw. That corpus does not exist here, and saying so is
cheaper than implying otherwise.

Out-of-scope consultations carry an EMPTY relevant set on purpose. They are
scored on precision only: anything returned above the threshold is a false
positive, and a system that never refuses is not a system that discriminates.

Run inside the AI worker::

    docker compose exec -T worker-ai python scripts/benchmark_rag.py
    docker compose exec -T worker-ai python scripts/benchmark_rag.py --ablation
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass

#: Consultation reference -> the CVs a correct ranking must surface.
#:
#: Keyed by file name because that is what survives a re-import; display names
#: are derived and would tie the gold set to the identity extractor it is
#: partly measuring.
GOLD: dict[str, set[str]] = {
    "CONS-2026-031": {  # entrepôt de données + gouvernance
        "lea-fontanier.html",
        "ines-tazi.html",
        "karim-bouaziz.html",
    },
    "CONS-2026-034": {  # reporting décisionnel
        "camille-rouvier.html",
        "sarra-jendoubi.html",
    },
    "CONS-2026-038": {  # intégration SIRH / paie
        "yanis-belkacem.html",
        "pierre-delaunay.html",
    },
    "CONS-2026-041": {  # prévision de la demande
        "thomas-vaugirard.html",
        "hugo-marsalet.html",
    },
    "CONS-2026-044": {  # Salesforce Service Cloud
        "nadia-chaabane.html",
        "melanie-ferrand.html",
    },
    "CONS-2026-047": {  # plateforme de données clients
        "karim-bouaziz.html",
        "lea-fontanier.html",
        "ines-tazi.html",
    },
    "CONS-2026-052": {  # agent conversationnel
        "hugo-marsalet.html",
        "thomas-vaugirard.html",
    },
    # Hors périmètre : rien ne doit remonter.
    "CONS-2026-055": set(),  # toiture
    "CONS-2026-058": set(),  # mobilier
    "CONS-2026-061": set(),  # nettoyage
}

#: Configurations compared by `--ablation`. The first is what shipped before
#: the measurement, the second is what ships now.
CONFIGS = [
    ("1200 car. (défaut)", 1200, 150),
    ("700 car.", 700, 100),
    ("380 car.", 380, 60),
    ("250 car. (retenu)", 250, 40),
]

#: Ranks reported. Beyond 5 a bid manager is not reading any more.
KS = (1, 3, 5)


@dataclass
class Scored:
    """One consultation's ranking under one configuration."""

    reference: str
    ranked: list[str]
    relevant: set[str]

    def precision_at(self, k: int) -> float | None:
        if not self.relevant:
            return None
        top = self.ranked[:k]
        return sum(1 for name in top if name in self.relevant) / max(len(top), 1)

    def recall_at(self, k: int) -> float | None:
        if not self.relevant:
            return None
        top = self.ranked[:k]
        return sum(1 for name in top if name in self.relevant) / len(self.relevant)

    def reciprocal_rank(self) -> float | None:
        if not self.relevant:
            return None
        for position, name in enumerate(self.ranked, start=1):
            if name in self.relevant:
                return 1.0 / position
        return 0.0

    def ndcg_at(self, k: int) -> float | None:
        if not self.relevant:
            return None
        gains = [
            1.0 / math.log2(position + 1)
            for position, name in enumerate(self.ranked[:k], start=1)
            if name in self.relevant
        ]
        ideal = [
            1.0 / math.log2(position + 1)
            for position in range(1, min(k, len(self.relevant)) + 1)
        ]
        return sum(gains) / sum(ideal) if ideal else None


def _mean(values: list[float | None]) -> float:
    present = [v for v in values if v is not None]
    return sum(present) / len(present) if present else 0.0


def _load():
    from app.db.models.cv import CV
    from app.db.models.tender import Tender
    from app.db.session import session_scope

    with session_scope() as session:
        cvs = [
            (row.original_filename, row.extracted_text or "")
            for row in session.query(CV).order_by(CV.original_filename).all()
            if (row.extracted_text or "").strip()
        ]
        tenders = {}
        for row in session.query(Tender).all():
            if row.reference in GOLD:
                tenders[row.reference] = "\n".join(
                    part for part in (row.title, row.description) if part
                )
    return cvs, tenders


def _rank(cvs, query_vector, embedder, chunk_chars, overlap_chars, cache):
    """CVs ordered by their best passage, which is how the matcher reads them."""
    from app.services.chunking import chunk_text

    def cosine(a, b):
        num = sum(x * y for x, y in zip(a, b))
        na = sum(x * x for x in a) ** 0.5
        nb = sum(y * y for y in b) ** 0.5
        return num / (na * nb) if na and nb else 0.0

    scored = []
    for name, text in cvs:
        key = (name, chunk_chars)
        if key not in cache:
            pieces = chunk_text(
                text, chunk_chars=chunk_chars, overlap_chars=overlap_chars, min_chars=60
            )
            cache[key] = embedder.encode_many([p.text for p in pieces]) or []
        vectors = cache[key]
        best = max((cosine(query_vector, v) for v in vectors), default=0.0)
        scored.append((best, name))
    scored.sort(reverse=True)
    return [name for _score, name in scored], dict((n, s) for s, n in scored)


def _evaluate(cvs, tenders, embedder, chunk_chars, overlap_chars, cache, floor):
    results: list[Scored] = []
    false_positives = 0
    for reference, query in sorted(tenders.items()):
        vector = embedder.encode(query)
        ranked, scores = _rank(cvs, vector, embedder, chunk_chars, overlap_chars, cache)
        relevant = GOLD[reference]
        results.append(Scored(reference, ranked, relevant))
        if not relevant:
            # An out-of-scope consultation: anything over the floor is noise a
            # bid manager would have had to read and dismiss.
            false_positives += sum(1 for name in ranked if scores[name] >= floor)
    return results, false_positives


def _report(label: str, results: list[Scored], false_positives: int) -> dict[str, float]:
    row = {"config": label}
    for k in KS:
        row[f"P@{k}"] = _mean([r.precision_at(k) for r in results])
        row[f"R@{k}"] = _mean([r.recall_at(k) for r in results])
        row[f"nDCG@{k}"] = _mean([r.ndcg_at(k) for r in results])
    row["MRR"] = _mean([r.reciprocal_rank() for r in results])
    row["faux positifs"] = float(false_positives)
    return row


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ablation", action="store_true", help="compare les découpages")
    parser.add_argument("--floor", type=float, default=0.45,
                        help="seuil au-dessus duquel un profil hors périmètre compte comme faux positif")
    args = parser.parse_args()

    from app.services.embeddings import get_embedder

    embedder = get_embedder()
    cvs, tenders = _load()

    missing = sorted(set(GOLD) - set(tenders))
    if missing:
        print(f"⚠ consultations absentes de la base : {', '.join(missing)}")
    gold_names = {name for names in GOLD.values() for name in names}
    unknown = sorted(gold_names - {name for name, _ in cvs})
    if unknown:
        print(f"⚠ CV du gold set absents de la base : {', '.join(unknown)}")
    if missing or unknown:
        print("  → les moyennes ci-dessous portent sur ce qui est présent.")
    print(f"{len(cvs)} CV · {len(tenders)} consultations · seuil {args.floor}")
    print()

    configs = CONFIGS if args.ablation else [("250 car. (retenu)", 250, 40)]
    cache: dict = {}
    rows = []
    for label, chunk_chars, overlap in configs:
        results, false_positives = _evaluate(
            cvs, tenders, embedder, chunk_chars, overlap, cache, args.floor
        )
        rows.append(_report(label, results, false_positives))

    columns = ["config"] + [f"P@{k}" for k in KS] + [f"R@{k}" for k in KS] + \
        [f"nDCG@{k}" for k in KS] + ["MRR", "faux positifs"]
    widths = {c: max(len(c), 10 if c != "config" else 20) for c in columns}
    print("  ".join(c.ljust(widths[c]) for c in columns))
    print("  ".join("-" * widths[c] for c in columns))
    for row in rows:
        cells = []
        for c in columns:
            value = row[c]
            cells.append(
                str(value).ljust(widths[c]) if isinstance(value, str)
                else (f"{value:.0f}" if c == "faux positifs" else f"{value:.3f}").ljust(widths[c])
            )
        print("  ".join(cells))

    if not args.ablation:
        print()
        print("détail par consultation :")
        results, _ = _evaluate(cvs, tenders, embedder, 250, 40, cache, args.floor)
        for r in results:
            if not r.relevant:
                print(f"  {r.reference}  hors périmètre — tête de classement : {r.ranked[0]}")
            else:
                hit = next((i for i, n in enumerate(r.ranked, 1) if n in r.relevant), None)
                print(f"  {r.reference}  premier profil pertinent au rang {hit} — {r.ranked[0]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
