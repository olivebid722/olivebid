"""Les avis d'exemple, pour la démonstration de l'import manuel.

`samples/` portait deux avis, tous deux déjà ingérés : les redéposer ne
montre que la détection de doublons. C'est une bonne chose à montrer, mais
c'est la seule que ces deux-là peuvent montrer.

Ce script en ajoute trois, choisis pour que l'import en démontre trois
comportements différents plutôt qu'un seul :

  * **207 — socle décisionnel.** Dans le périmètre, décisionnel, et rédigé
    pour que le rapprochement remonte les consultantes BI du corpus.
  * **214 — migration Salesforce.** Dans le périmètre, autre ligne de
    service : la détection doit le classer aussi haut, sur d'autres mots.
  * **221 — espaces verts.** Hors périmètre. Le verrou de domaine métier doit
    l'écarter malgré un dossier aussi fourni que les deux autres — c'est
    justement ce qui rend le refus probant.

**Pourquoi des phrases longues.** L'extracteur ne retient un passage comme
exigence que s'il dépasse 120 caractères et porte un marqueur d'obligation.
Un avis écrit en tirets produit zéro exigence, donc une matrice de conformité
à 0 % et une proposition creuse — la leçon déjà tirée sur le corpus `seed`.

    python backend/scripts/build_samples.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

DEFAULT_OUT = Path(__file__).resolve().parent.parent.parent / "samples"

#: Les polices de base de fpdf sont en latin-1. Plutôt que d'embarquer une
#: fonte Unicode de plusieurs centaines de kilo-octets dans un dépôt pour
#: trois apostrophes, on translittère les quelques signes concernés.
_SUBSTITUTIONS = {
    "’": "'", "‘": "'", "“": '"', "”": '"',
    "—": "-", "–": "-", "…": "...", "œ": "oe",
    "Œ": "OE", " ": " ", " ": " ",
}


def _latin1(text: str) -> str:
    for source, target in _SUBSTITUTIONS.items():
        text = text.replace(source, target)
    return text.encode("latin-1", "replace").decode("latin-1")


AVIS = [
    {
        "fichier": "ao-2026-207-socle-decisionnel.pdf",
        "entete": "GROUPE BELLEVUE DISTRIBUTION - DIRECTION DES SYSTEMES D'INFORMATION",
        "numero": "AVIS DE CONSULTATION N° 207/2026",
        "objet": (
            "Construction d'un socle décisionnel groupe et refonte des tableaux "
            "de bord de pilotage commercial, logistique et financier."
        ),
        "acheteur": "Groupe Bellevue Distribution",
        "publication": "28 octobre 2026",
        "limite": "18 décembre 2026 à 12h00",
        "budget": "340 000 EUR",
        "lieu": "Lyon, France",
        "articles": [
            (
                "Article 1 - Périmètre de la prestation",
                "Le titulaire doit concevoir et construire un socle décisionnel "
                "alimenté par les systèmes de caisse, d'approvisionnement et de "
                "comptabilité des quarante-deux magasins du groupe. La maîtrise "
                "de Snowflake, dbt et SQL est exigée, et le candidat décrira la "
                "stratégie de modélisation retenue ainsi que la façon dont elle "
                "absorbe l'ouverture d'un nouveau magasin sans reprise.",
            ),
            (
                "Article 2 - Restitution et tableaux de bord",
                "Le titulaire doit livrer une couche sémantique commune aux trois "
                "directions, puis les tableaux de bord qui s'appuient dessus. La "
                "maîtrise de Power BI et de DAX est exigée. Le candidat décrira "
                "le dispositif de recette prouvant l'équivalence des chiffres "
                "publiés avant et après bascule, direction par direction.",
            ),
            (
                "Article 3 - Profil des intervenants",
                "L'intervenant positionné comme consultant décisionnel doit "
                "justifier d'au moins cinq ans d'expérience sur des missions "
                "comparables, avec une maîtrise opérationnelle de Power BI, DAX "
                "et SQL. Une expérience de la modélisation dimensionnelle en "
                "environnement multi-direction est requise et sera appréciée sur "
                "références nommées.",
            ),
            (
                "Article 4 - Modalités",
                "La prestation est prévue pour une durée de dix mois. L'équipe "
                "attendue est de trois à cinq consultants. Le candidat doit "
                "préciser la composition nominative de son équipe et joindre les "
                "curriculum vitae correspondants.",
            ),
        ],
    },
    {
        "fichier": "ao-2026-214-migration-salesforce.pdf",
        "entete": "MAISON LAVERGNE - DIRECTION DE LA RELATION CLIENT",
        "numero": "AVIS DE CONSULTATION N° 214/2026",
        "objet": (
            "Migration vers Salesforce Sales Cloud, reprise de l'historique "
            "commercial et automatisation des parcours de relance."
        ),
        "acheteur": "Maison Lavergne",
        "publication": "30 octobre 2026",
        "limite": "9 janvier 2027 à 17h00",
        "budget": "420 000 EUR",
        "lieu": "Paris, France",
        "articles": [
            (
                "Article 1 - Périmètre de la prestation",
                "Le titulaire doit assurer la migration de l'outil commercial "
                "existant vers Salesforce Sales Cloud pour les six filiales de la "
                "maison. La maîtrise de Salesforce, Apex et Lightning est exigée, "
                "et le candidat décrira la stratégie de bascule filiale par "
                "filiale ainsi que les arbitrages de personnalisation retenus.",
            ),
            (
                "Article 2 - Reprise de l'historique",
                "Le titulaire doit reprendre l'historique commercial des huit "
                "dernières années sans perte de piste d'audit. La maîtrise de "
                "Salesforce et d'Apex est exigée. Le candidat décrira la méthode "
                "de rapprochement des doublons et le traitement réservé aux cas "
                "que l'automatisation ne résout pas.",
            ),
            (
                "Article 3 - Automatisation des parcours",
                "Le titulaire doit automatiser les parcours de relance "
                "commerciale et leur suivi jusqu'à la conclusion. La maîtrise de "
                "Salesforce Flow est exigée, et le candidat décrira les règles "
                "d'escalade ainsi que leur paramétrage par filiale.",
            ),
            (
                "Article 4 - Profil des intervenants",
                "L'intervenant positionné comme consultant Salesforce doit "
                "justifier d'au moins six ans d'expérience sur des déploiements "
                "comparables, avec une maîtrise opérationnelle de Salesforce, "
                "Apex et Salesforce Flow. Une expérience d'un déploiement "
                "multi-filiales dans la distribution ou le luxe est requise et "
                "sera appréciée sur références nommées.",
            ),
        ],
    },
    {
        "fichier": "ao-2026-221-espaces-verts.pdf",
        "entete": "COMMUNE DE SAINT-MARTIN-DES-VIGNES - SERVICES TECHNIQUES",
        "numero": "AVIS DE CONSULTATION N° 221/2026",
        "objet": (
            "Entretien des espaces verts communaux, élagage des alignements "
            "d'arbres et fleurissement saisonnier."
        ),
        "acheteur": "Commune de Saint-Martin-des-Vignes",
        "publication": "29 octobre 2026",
        "limite": "15 décembre 2026 à 16h00",
        "budget": "185 000 EUR",
        "lieu": "Saint-Martin-des-Vignes, France",
        "articles": [
            (
                "Article 1 - Périmètre de la prestation",
                "Le titulaire doit assurer la tonte, la taille et le "
                "désherbage de dix-huit hectares d'espaces verts communaux, "
                "selon un calendrier d'intervention arrêté avec les services "
                "techniques. Le candidat décrira les moyens matériels affectés "
                "et la fréquence de passage retenue par site.",
            ),
            (
                "Article 2 - Élagage",
                "Le titulaire doit procéder à l'élagage des alignements "
                "d'arbres de voirie, dans le respect des périodes de nidification "
                "et des prescriptions de l'arborétum municipal. Une certification "
                "de taille raisonnée est exigée pour les intervenants affectés à "
                "ce poste.",
            ),
            (
                "Article 3 - Profil des intervenants",
                "L'intervenant doit justifier d'au moins trois ans d'expérience "
                "en entretien d'espaces verts et détenir le certificat "
                "d'aptitude à la conduite d'engins de tonte autoportés. Une "
                "expérience du fleurissement saisonnier en collectivité est "
                "requise.",
            ),
            (
                "Article 4 - Modalités",
                "Le marché est conclu pour une durée d'un an, reconductible "
                "trois fois. Le candidat doit préciser les effectifs affectés et "
                "joindre les attestations de qualification correspondantes.",
            ),
        ],
    },
]


def _write(avis: dict, out: Path) -> Path:
    from fpdf import FPDF, XPos, YPos

    def bloc(pdf, hauteur: float, texte: str) -> None:
        """Un paragraphe, curseur ramené à la marge gauche.

        Par défaut  laisse le curseur au bout de la dernière
        ligne. Deux appels de suite, et le second ne dispose plus que de
        quelques centièmes de millimètre : fpdf refuse alors de tracer le
        moindre caractère, pour une raison qui n'a rien à voir avec le texte.
        """
        pdf.multi_cell(0, hauteur, _latin1(texte),
                       new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    # Les marges avant la page, pas après : `add_page` place le curseur sur la
    # marge en vigueur, et `multi_cell(0, …)` déduit sa largeur de la position
    # courante. Posées ensuite, elles laissent une largeur nulle et fpdf
    # refuse de tracer le moindre caractère.
    pdf.set_margins(20, 18, 20)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 9)
    bloc(pdf, 5, avis["entete"])
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 13)
    bloc(pdf, 7, avis["numero"])
    pdf.ln(2)

    pdf.set_font("Helvetica", "", 10)
    bloc(pdf, 5, f"Objet : {avis['objet']}")
    pdf.ln(2)
    for etiquette, valeur in (
        ("Acheteur", avis["acheteur"]),
        ("Date de publication", avis["publication"]),
        ("Date limite de remise des offres", avis["limite"]),
        ("Budget estimatif", avis["budget"]),
        ("Lieu d'exécution", avis["lieu"]),
    ):
        bloc(pdf, 5, f"{etiquette} : {valeur}")
    pdf.ln(4)

    for titre, corps in avis["articles"]:
        pdf.set_font("Helvetica", "B", 10)
        bloc(pdf, 6, titre)
        pdf.set_font("Helvetica", "", 10)
        bloc(pdf, 5, corps)
        pdf.ln(3)

    cible = out / avis["fichier"]
    pdf.output(str(cible))
    return cible


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)

    for avis in AVIS:
        chemin = _write(avis, out)
        print(f"écrit      {chemin.name} ({chemin.stat().st_size:,} octets)")
    print(f"           {len(AVIS)} avis, dont 1 hors périmètre")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
