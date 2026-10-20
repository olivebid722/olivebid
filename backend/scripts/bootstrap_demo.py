"""Charger le jeu de démonstration dans une pile fraîchement démarrée.

Un clone neuf démarre sur une base vide. Les données de démonstration sont
versionnées — douze avis, quatorze CV, huit références, sous
``backend/data/seed/`` — mais rien ne les charge : l'ingestion passe par les
mêmes validations que n'importe quel import, et une base pré-remplie par un
dump contournerait précisément ce qu'il y a à montrer.

Ce script fait donc ce qu'un opérateur ferait, par l'API publique :

1. il attend que la pile réponde ;
2. il fabrique les gabarits manquants ;
3. il les dépose ;
4. il lance une collecte sur la source ``seed`` ;
5. il importe les CV ;
6. il crée les références projets.

**Il est rejouable.** Chaque étape regarde d'abord ce qui existe déjà : un
gabarit déjà déposé n'est pas redéposé en v2, un CV déjà importé est ignoré,
une référence déjà présente n'est pas dupliquée. Les avis se dédupliquent
d'eux-mêmes. Le relancer après un échec partiel reprend là où il s'est
arrêté.

Pas de dépendance : seule la bibliothèque standard est utilisée, comme pour
``fetch_models.py``. Les gabarits, eux, sont fabriqués dans un conteneur
jetable — ``backend/config`` est monté en lecture seule dans la pile, et leur
fabrication réclame ``docxtpl`` et ``python-pptx``, qu'on ne peut pas exiger
de la machine hôte.

    python backend/scripts/bootstrap_demo.py
"""

from __future__ import annotations

import json
import mimetypes
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # backend/
REPO = ROOT.parent                                     # racine du dépôt
SEED = ROOT / "data" / "seed"
TEMPLATES_DIR = ROOT / "config" / "templates"

BASE = os.environ.get("OLIVEBID_API", "http://localhost:3000/api")
KEY = os.environ.get("OLIVEBID_API_KEY", "dev-local-key")

#: Les cinq gabarits, avec le script qui les fabrique et l'identité sous
#: laquelle ils sont déposés. L'ordre n'a pas d'importance.
TEMPLATES = [
    ("cv_olivesoft", "CV adapté OliveSoft", "cv",
     "build_default_template.py", "cv_olivesoft.docx"),
    ("fiche_consultant", "Fiche consultant", "fiche_expert",
     "build_expert_template.py", "fiche_consultant.docx"),
    ("lettre_accompagnement", "Lettre d'accompagnement", "lettre",
     "build_letter_template.py", "lettre_accompagnement.docx"),
    ("matrice_conformite", "Matrice de conformité", "matrice_conformite",
     "build_matrix_template.py", "matrice_conformite.docx"),
    ("proposition_commerciale", "Proposition commerciale", "presentation",
     "build_deck_template.py", "proposition_commerciale.pptx"),
]


# --------------------------------------------------------------------------
def say(step: str, detail: str = "") -> None:
    print(f"  {step:<34} {detail}".rstrip(), flush=True)


def call(
    path: str,
    *,
    method: str = "GET",
    body: dict | None = None,
    files: list[tuple[str, Path]] | None = None,
    fields: dict[str, str] | None = None,
    timeout: float = 120.0,
):
    """Un appel à l'API. `files` bascule en multipart, écrit à la main."""
    url = BASE.rstrip("/") + path
    headers = {"X-API-Key": KEY}
    data: bytes | None = None

    if files:
        boundary = "----olivebid" + uuid.uuid4().hex
        parts: list[bytes] = []
        for name, value in (fields or {}).items():
            parts.append(
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
                f"{value}\r\n".encode()
            )
        for name, path_obj in files:
            ctype = mimetypes.guess_type(path_obj.name)[0] or "application/octet-stream"
            parts.append(
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{name}"; '
                f'filename="{path_obj.name}"\r\n'
                f"Content-Type: {ctype}\r\n\r\n".encode()
            )
            parts.append(path_obj.read_bytes())
            parts.append(b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        data = b"".join(parts)
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"

    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = response.read()
    return json.loads(payload) if payload else {}


def explain(exc: urllib.error.HTTPError) -> str:
    """Le message de l'API plutôt que « HTTP Error 422 »."""
    try:
        return json.loads(exc.read()).get("message", str(exc))
    except Exception:
        return str(exc)


# --------------------------------------------------------------------------
def wait_for_api(attempts: int = 60) -> None:
    for remaining in range(attempts, 0, -1):
        try:
            health = call("/health/ready", timeout=10)
            if health.get("status") == "ready":
                say("API", "prête")
                return
        except Exception:
            pass
        if remaining == attempts:
            say("API", "en attente…")
        time.sleep(3)
    sys.exit(
        "L'API n'a pas répondu. Vérifiez `docker compose ps`, puis relancez\n"
        "`bash backend/scripts/preflight.sh`."
    )


def build_templates() -> None:
    """Fabriquer les gabarits absents, dans un conteneur jetable.

    `backend/config` est monté en lecture seule dans la pile — c'est voulu,
    une pile qui peut réécrire sa propre configuration n'est pas reproductible
    — donc la fabrication passe par un conteneur à part qui le monte en
    écriture. Un `docker compose run` coûte quelques secondes ; exiger
    `docxtpl` et `python-pptx` sur la machine de chaque juré en coûterait
    beaucoup plus.
    """
    missing = [t for t in TEMPLATES if not (TEMPLATES_DIR / t[4]).exists()]
    if not missing:
        say("Gabarits", "déjà fabriqués")
        return

    say("Gabarits", f"{len(missing)} à fabriquer")
    for key, _label, _kind, script, filename in missing:
        command = [
            "docker", "compose", "run", "--rm", "--no-deps",
            "-v", f"{REPO / 'backend' / 'config'}:/app/config",
            "api", "python", f"scripts/{script}",
        ]
        result = subprocess.run(
            command, cwd=REPO, capture_output=True, text=True
        )
        if result.returncode != 0 or not (TEMPLATES_DIR / filename).exists():
            sys.exit(
                f"La fabrication de « {key} » a échoué :\n"
                f"{(result.stderr or result.stdout).strip()[-800:]}"
            )
        say("", f"{filename} ✓")


def upload_templates() -> None:
    present = {item["key"] for item in call("/templates")["items"]}
    added = 0
    for key, label, kind, _script, filename in TEMPLATES:
        if key in present:
            continue
        path = TEMPLATES_DIR / filename
        if not path.exists():
            say("", f"{filename} absent — ignoré")
            continue
        try:
            call(
                "/templates",
                method="POST",
                files=[("file", path)],
                fields={"key": key, "label": label, "kind": kind},
            )
            added += 1
        except urllib.error.HTTPError as exc:
            sys.exit(f"Dépôt de « {key} » refusé : {explain(exc)}")
    say("Gabarits déposés", f"{added} ajoutés, {len(present)} déjà là")


def scrape_seed() -> None:
    """Collecter les avis de démonstration, puis attendre la fin."""
    before = call("/tenders/stats/overview")["total_tenders"]
    job = call(
        "/scrape",
        method="POST",
        body={"connectors": ["seed"], "filters": {"max_results_per_source": 50}},
    )
    job_id = job["job_id"]
    say("Collecte « seed »", "lancée…")

    for _ in range(80):
        time.sleep(3)
        state = call(f"/scrape/jobs/{job_id}")
        if state["status"] not in {"running", "pending"}:
            break
    else:
        say("", "toujours en cours — poursuite sans attendre")
        return

    after = call("/tenders/stats/overview")["total_tenders"]
    say("Avis", f"{after} au total ({after - before} nouveaux)")


def upload_cvs() -> None:
    # 200 est le plafond que l'API accepte ; au-delà elle répond 422. Le jeu
    # de démonstration en compte quatorze, la pagination n'a donc pas lieu
    # d'être ici — mais la borne, si.
    existing = {item["original_filename"] for item in call("/cvs?page_size=200")["items"]}
    added = skipped = 0
    for path in sorted((SEED / "cvs").glob("*.html")):
        if path.name in existing:
            skipped += 1
            continue
        try:
            call("/cvs", method="POST", files=[("file", path)], fields={"source": "seed"})
            added += 1
        except urllib.error.HTTPError as exc:
            say("", f"{path.name} refusé : {explain(exc)}")
    say("CV", f"{added} importés, {skipped} déjà présents")


def create_references() -> None:
    existing = {item["title"] for item in call("/references?page_size=200")["items"]}
    added = skipped = 0
    for path in sorted((SEED / "references").glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("title") in existing:
            skipped += 1
            continue
        try:
            call("/references", method="POST", body=payload)
            added += 1
        except urllib.error.HTTPError as exc:
            say("", f"{path.name} refusé : {explain(exc)}")
    say("Références projets", f"{added} créées, {skipped} déjà présentes")


# --------------------------------------------------------------------------
def main() -> int:
    print("\nChargement du jeu de démonstration OliveBid")
    print(f"  API : {BASE}\n")

    wait_for_api()
    build_templates()
    upload_templates()
    scrape_seed()
    upload_cvs()
    create_references()

    print("\n  Terminé. Ouvrez http://localhost:3000\n")
    print("  Il reste une chose qu'aucun script ne doit faire à votre place :")
    print("  figer une sélection et valider un dossier. C'est le verrou humain,")
    print("  et le traverser est la meilleure façon de voir ce que fait le produit.\n")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nInterrompu. Le script est rejouable : relancez-le.")
        raise SystemExit(130)
