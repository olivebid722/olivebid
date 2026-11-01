"""Build the OliveBid demonstration feed.

The challenge brief allows detection from "public datasets, simulated feeds, or
structured inputs". This is the simulated feed: a static portal served from
disk by the ``seed`` connector, so the whole pipeline — scraping job → parse →
validate → dedup → store → score → notify — runs end to end with no network
and the same result every time.

**Why a script and not ten HTML files in git.** Same reason the templates are
generated: the data is the diff. A reviewer sees a consultation added, a budget
changed or a service line retargeted, instead of "eleven files changed, 14 KB".
Extending the corpus is editing a list, not copying markup.

**Why three of them cannot match.** A corpus where everything is in scope
proves nothing: the ranking looks perfect because it was never asked to refuse
anything. Consultations 8 to 10 — roofing, office furniture, cleaning — exist
to be scored near zero. If they ever climb, the service catalogue has drifted
and the demo says so before the jury does.

EVERYTHING HERE IS FABRICATED. The buyers do not exist, and the amounts and
dates were chosen to be plausible, not real. The consultations are modelled on
the four case studies OliveSoft publishes — CRM for fashion, data activation
for sales, AI demand forecasting, unified HRIS — because a corpus that matches
the company's actual market is the one that shows whether the matching works.

Run from ``backend/``::

    python scripts/build_seed_feed.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Le dossier de ce script, explicitement : lance en mode isole (`python -I`)
# ou importe depuis ailleurs, Python ne l'ajoute pas lui-meme, et l'import
# ci-dessous echouerait pour une raison sans rapport avec le sujet.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from seed_dossiers import render_dossier

DEFAULT_OUT = Path("data/seed/pages")

#: Rows per listing page. Two pages exercise the pagination path; a single page
#: would leave `stop_on_empty_page` untested in the demo.
PER_PAGE = 5


#: ``line`` is documentation, not data: it records which OliveSoft service line
#: each consultation is meant to hit, so a drift in the scoring catalogue can be
#: read against intent. Nothing consumes it.
CONSULTATIONS = [
    {
        "ref": "CONS-2026-031",
        "line": "Data Platform",
        "title": "Mise en place d'un entrepôt de données et de sa gouvernance",
        "buyer": "Groupe Tessandier Distribution",
        "published": "02/09/2026",
        "deadline": "20/10/2026",
        "budget": "420 000,00 EUR",
        "location": "Lyon",
        "sector": "Distribution spécialisée",
        "cpv": ["72300000", "48600000"],
        "description": """
        Le groupe exploite aujourd'hui sept bases de données métier sans
        référentiel commun, ce qui rend tout chiffre consolidé discutable. La
        consultation porte sur la conception et la mise en œuvre d'un entrepôt
        de données centralisé sur Snowflake, la définition d'un modèle en
        couches (brut, métier, exposition), la reprise de l'historique sur cinq
        ans, et la mise en place d'une gouvernance des données : catalogue,
        propriétaires, règles de qualité et traçabilité des transformations.
        Le prestataire assurera également le transfert de compétences vers
        l'équipe interne et une assistance de six mois après la mise en
        service.
        """,
    },
    {
        "ref": "CONS-2026-034",
        "line": "BI & Dashboarding",
        "title": "Refonte du reporting décisionnel et des tableaux de bord de pilotage",
        "buyer": "Nordelia Retail",
        "published": "04/09/2026",
        "deadline": "28/10/2026",
        "budget": "185 000,00 EUR",
        "location": "Lille",
        "sector": "Commerce de détail",
        "cpv": ["72200000"],
        "description": """
        Le pilotage repose sur une quarantaine de classeurs Excel reconstruits
        chaque mois à la main, avec des écarts récurrents entre directions. La
        prestation attendue couvre la définition des indicateurs avec les
        métiers, la construction d'une couche sémantique partagée, et la
        réalisation de tableaux de bord sous Power BI pour les directions
        commerciale, logistique et financière. Une attention particulière est
        portée à la performance d'affichage sur des volumes de l'ordre de
        quarante millions de lignes, et à l'autonomie des utilisateurs sur la
        création de leurs propres vues.
        """,
    },
    {
        "ref": "CONS-2026-038",
        "line": "Data Integration",
        "title": "Urbanisation des flux et intégration du SIRH avec la paie",
        "buyer": "Vallery Industries",
        "published": "05/09/2026",
        "deadline": "03/11/2026",
        "budget": "310 000,00 EUR",
        "location": "Paris",
        "sector": "Industrie manufacturière",
        "cpv": ["72250000", "48450000"],
        "description": """
        Le groupe déploie SAP SuccessFactors sur onze pays et doit l'articuler
        avec sept systèmes de paie locaux, un annuaire interne et l'outil de
        gestion des temps. La consultation porte sur la conception et la mise
        en œuvre des flux d'intégration temps réel et batch, la gestion des
        rejets et des reprises, et la supervision des échanges. Les candidats
        préciseront la plateforme d'intégration retenue — MuleSoft, Talend ou
        équivalent — et justifieront leur choix au regard des volumes et des
        contraintes de confidentialité des données de paie.
        """,
    },
    {
        "ref": "CONS-2026-041",
        "line": "AI Development",
        "title": "Modèle de prévision de la demande et tableaux de bord associés",
        "buyer": "Comptoir Minéral Atlantique",
        "published": "08/09/2026",
        "deadline": "10/11/2026",
        "budget": "260 000,00 EUR",
        "location": "Nantes",
        "sector": "Négoce de matières premières",
        "cpv": ["72316000"],
        "description": """
        Les prévisions d'approvisionnement sont aujourd'hui établies à dire
        d'expert, avec un taux d'erreur qui pèse directement sur les coûts de
        stockage. La prestation couvre la construction d'un modèle prédictif
        exploitant l'historique de commandes, la saisonnalité et des variables
        externes, son industrialisation, et la restitution des prévisions dans
        un tableau de bord destiné aux acheteurs. Les candidats décriront leur
        approche d'apprentissage automatique, la méthode d'évaluation retenue
        et la façon dont un acheteur peut comprendre — et contester — une
        prévision.
        """,
    },
    {
        "ref": "CONS-2026-044",
        "line": "Salesforce Ecosystem",
        "title": "Déploiement de Salesforce Service Cloud et reprise de l'historique client",
        "buyer": "Maison Berthail",
        "published": "09/09/2026",
        "deadline": "14/11/2026",
        "budget": "395 000,00 EUR",
        "location": "Paris",
        "sector": "Maroquinerie de luxe",
        "cpv": ["72212400"],
        "description": """
        Le service client est réparti sur quatre outils hérités d'acquisitions
        successives, sans vision unifiée du porteur de commande. La maison
        souhaite déployer Salesforce Service Cloud sur neuf pays, reprendre
        l'historique des interactions, et automatiser les parcours de
        réclamation et de réparation. La prestation inclut le paramétrage, les
        développements spécifiques en Apex lorsque la configuration ne suffit
        pas, l'intégration au système de gestion des commandes, et la conduite
        du changement auprès de cent vingt conseillers.
        """,
    },
    {
        "ref": "CONS-2026-047",
        "line": "Data Integration + Data Platform",
        "title": "Plateforme d'unification de la donnée client pour une enseigne de mode",
        "buyer": "Enseigne Lumen Mode",
        "published": "11/09/2026",
        "deadline": "18/11/2026",
        "budget": "480 000,00 EUR",
        "location": "Bordeaux",
        "sector": "Mode et e-commerce",
        "cpv": ["72300000", "72212400"],
        "description": """
        La connaissance client est éclatée entre le site marchand, le programme
        de fidélité, les caisses magasin et l'outil d'emailing, si bien qu'un
        même client existe plusieurs fois sans que rien ne les rapproche. La
        consultation porte sur la construction d'une plateforme d'unification :
        collecte des flux, résolution d'identité, référentiel client unique,
        et exposition vers les outils d'activation. Les candidats détailleront
        leur approche de la qualité des données et de la conformité au RGPD,
        notamment la gestion du consentement et du droit à l'effacement.
        """,
    },
    {
        "ref": "CONS-2026-052",
        "line": "AI Development",
        "title": "Agent conversationnel d'accompagnement des déposants",
        "buyer": "Agence de la Propriété Intellectuelle",
        "published": "12/09/2026",
        "deadline": "25/11/2026",
        "budget": "215 000,00 EUR",
        "location": "Tunis",
        "sector": "Administration publique",
        "cpv": ["72212900"],
        "description": """
        La procédure de dépôt génère un volume d'appels et de courriels que les
        agents ne peuvent plus absorber, pour des questions très majoritairement
        répétitives. L'agence souhaite mettre en place un agent conversationnel
        capable de répondre à partir du corpus réglementaire et des guides de
        procédure, de qualifier une demande, et de passer la main à un agent
        humain dès que la question sort du cadre. Les candidats préciseront
        comment une réponse est rattachée à sa source réglementaire, et ce que
        le système fait lorsqu'il ne sait pas.
        """,
    },
    # ── Hors périmètre. Ils existent pour être refusés. ────────────────────
    {
        "ref": "CONS-2026-055",
        "line": "(hors périmètre — bâtiment)",
        "title": "Travaux de réfection de la toiture du siège administratif",
        "buyer": "Office Régional de l'Habitat",
        "published": "12/09/2026",
        "deadline": "30/10/2026",
        "budget": "640 000,00 EUR",
        "location": "Sfax",
        "sector": "Bâtiment et travaux publics",
        "cpv": ["45261000"],
        "description": """
        Les travaux portent sur la dépose de la couverture existante, le
        traitement de la charpente, la pose d'une étanchéité multicouche et la
        reprise des descentes d'eaux pluviales sur un bâtiment de quatre mille
        mètres carrés occupé pendant le chantier. Le lot comprend également les
        installations de chantier et la remise en état des abords.
        """,
    },
    {
        "ref": "CONS-2026-058",
        "line": "(hors périmètre — fourniture)",
        "title": "Fourniture et installation de mobilier de bureau",
        "buyer": "Centre Hospitalier de Mornag",
        "published": "13/09/2026",
        "deadline": "05/11/2026",
        "budget": "98 000,00 EUR",
        "location": "Mornag",
        "sector": "Fournitures",
        "cpv": ["39130000"],
        "description": """
        La consultation porte sur la fourniture, la livraison et l'installation
        de postes de travail, de sièges ergonomiques et de rangements pour les
        services administratifs, ainsi que sur l'enlèvement et le recyclage du
        mobilier remplacé.
        """,
    },
    {
        "ref": "CONS-2026-061",
        "line": "(hors périmètre — services généraux)",
        "title": "Prestation de nettoyage et d'entretien des locaux",
        "buyer": "Société des Transports Urbains",
        "published": "15/09/2026",
        "deadline": "12/11/2026",
        "budget": "155 000,00 EUR",
        "location": "Tunis",
        "sector": "Services généraux",
        "cpv": ["90910000"],
        "description": """
        Le marché couvre le nettoyage quotidien des bureaux, des ateliers et des
        sanitaires, l'entretien périodique des vitrages, et la fourniture des
        consommables sanitaires, sur trois sites et pour une durée de trois ans
        reconductible.
        """,
    },
]


def _clean(text: str) -> str:
    """Collapse an indented triple-quoted block into one paragraph."""
    return " ".join(text.split())


def _listing(rows: list[dict], page: int) -> str:
    cells = "\n".join(
        f"""    <tr>
      <td class="ref">{c['ref']}</td>
      <td class="title"><a href="detail_{c['ref'].lower()}.html">{c['title']}</a></td>
      <td class="buyer">{c['buyer']}</td>
      <td class="published">{c['published']}</td>
      <td class="deadline">{c['deadline']}</td>
      <td class="budget">{c['budget']}</td>
    </tr>"""
        for c in rows
    )
    return f"""<!DOCTYPE html>
<html lang="fr">
<head><meta charset="utf-8"><title>Consultations — page {page}</title></head>
<body>
<h1>Consultations publiées</h1>
<table class="tenders">
  <thead>
    <tr><th>Référence</th><th>Objet</th><th>Acheteur</th><th>Publication</th><th>Date limite</th><th>Montant</th></tr>
  </thead>
  <tbody>
{cells}
  </tbody>
</table>
</body>
</html>
"""


def _detail(c: dict) -> str:
    cpv = " ".join(f'<span class="cpv">{code}</span>' for code in c["cpv"])

    # Le contexte, puis le cahier des charges quand la consultation en a
    # un. Les deux vivent dans `div.description` parce que c'est ce que le
    # connecteur lit, et que le rapprochement concatene ensuite
    # `description` et `extracted_text` : ecrire ailleurs reviendrait a
    # ecrire nulle part.
    corps = _clean(c["description"])
    dossier = render_dossier(c["ref"])
    if dossier:
        blocs = dossier.split("\n\n")
        corps += "\n" + "\n".join(f"  <p>{_clean(b)}</p>" for b in blocs)

    return f"""<!DOCTYPE html>
<html lang="fr">
<head><meta charset="utf-8"><title>{c['ref']}</title></head>
<body>
<h1>{c['title']}</h1>
<div class="description">
  {corps}
</div>
<p>Acheteur : <span class="buyer">{c['buyer']}</span></p>
<p>Date limite : <span class="deadline">{c['deadline']}</span></p>
<p>Montant estimé : <span class="budget">{c['budget']}</span></p>
<p>Lieu d'exécution : <span class="location">{c['location']}</span></p>
<p>Secteur : <span class="sector">{c['sector']}</span></p>
<p>CPV : {cpv}</p>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)

    pages = [
        CONSULTATIONS[i : i + PER_PAGE] for i in range(0, len(CONSULTATIONS), PER_PAGE)
    ]
    for index, rows in enumerate(pages, start=1):
        (out / f"listing_page_{index}.html").write_text(
            _listing(rows, index), encoding="utf-8"
        )

    for c in CONSULTATIONS:
        (out / f"detail_{c['ref'].lower()}.html").write_text(_detail(c), encoding="utf-8")

    in_scope = [c for c in CONSULTATIONS if not c["line"].startswith("(")]
    print(f"écrit      {out}")
    print(f"           {len(pages)} page(s) de liste, {len(CONSULTATIONS)} détails")
    print(f"           {len(in_scope)} dans le périmètre, "
          f"{len(CONSULTATIONS) - len(in_scope)} à refuser")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
