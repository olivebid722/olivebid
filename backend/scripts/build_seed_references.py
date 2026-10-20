"""Build the demonstration reference library.

Eight delivered projects, written as the JSON bodies `POST /references`
accepts. Five are derived from the case studies OliveSoft publishes on its own
site; three are plausible extensions across the same service lines.

**Why every client is anonymous.** `client_nameable` is false everywhere and
`client_label` names a sector instead. The jury *is* OliveSoft: they know their
clients and their numbers, and a fabricated project sheet bearing a real client
name would be spotted immediately and would deserve to be. Describing the
client by sector keeps the reference useful — a luxury brief matches "une
maison de maroquinerie" — while claiming nothing on anyone's behalf. The model
supports naming, the corpus simply never exercises it.

**Why the outcomes are modest.** An invented "+40% de chiffre d'affaires" is
free to write and impossible to defend. Where the published case study states a
result, it is paraphrased; where it does not, the outcome describes what
changed operationally rather than inventing a percentage.

`provenance` records which is which: `public` for a reference traceable to a
published page, `seed` for one built for the demonstration. A reader can then
tell an argument that can be checked from one that must be trusted.

Run from ``backend/``::

    python scripts/build_seed_references.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

DEFAULT_OUT = Path("data/seed/references")

SITE = "https://www.olivesoft.fr/en"

REFERENCES = [
    {
        "title": "Plateforme d'unification de la donnée client pour une enseigne de mode",
        "service_line": "Data Platform",
        "sector": "Mode et e-commerce",
        "client_label": "Une enseigne de mode internationale",
        "client_nameable": False,
        "context": "La connaissance client était éclatée entre le site marchand, le programme "
                   "de fidélité, les caisses magasin et l'outil d'emailing. Un même client "
                   "existait plusieurs fois sans que rien ne rapproche ses identités, ce qui "
                   "rendait toute segmentation discutable.",
        "solution": "Collecte des flux issus des quatre systèmes, résolution d'identité, "
                    "construction d'un référentiel client unique et exposition vers les outils "
                    "d'activation. Gestion du consentement et du droit à l'effacement intégrée "
                    "au référentiel plutôt qu'ajoutée après coup.",
        "outcome": "Une vue client unique servant à la fois le marketing et le service client, "
                   "là où chaque équipe maintenait sa propre liste.",
        "technologies": ["Snowflake", "Talend", "SQL", "résolution d'identité",
                         "référentiel client unique", "RGPD"],
        "year_start": 2023, "year_end": 2024, "duration_months": 11, "team_size": 5,
        "budget_band": "250 à 500 k€",
        "provenance": "public",
        "source_url": f"{SITE}/article/turning-data-overload-into-clear-customer-insights",
    },
    {
        "title": "Activation de la donnée commerciale pour un distributeur",
        "service_line": "BI & Dashboarding",
        "sector": "Distribution spécialisée",
        "client_label": "Un distributeur spécialisé européen",
        "client_nameable": False,
        "context": "Les équipes commerciales pilotaient sur des extractions reconstruites à la "
                   "main chaque mois, avec des écarts récurrents entre directions et aucune "
                   "définition partagée des indicateurs.",
        "solution": "Cadrage des indicateurs avec les métiers, construction d'une couche "
                    "sémantique commune et réalisation des tableaux de bord sous Power BI pour "
                    "les directions commerciale, logistique et financière.",
        "outcome": "Un jeu d'indicateurs unique opposable entre directions, et un reporting "
                   "mensuel qui ne se reconstruit plus à la main.",
        "technologies": ["Power BI", "SQL", "couche sémantique", "DAX",
                         "modélisation dimensionnelle"],
        "year_start": 2023, "year_end": 2024, "duration_months": 8, "team_size": 4,
        "budget_band": "120 à 250 k€",
        "provenance": "public",
        "source_url": f"{SITE}/article/from-fragmented-data-to-growth",
    },
    {
        "title": "Prévision de la demande par apprentissage automatique et tableaux de bord",
        "service_line": "AI Development",
        "sector": "Négoce de matières premières",
        "client_label": "Un fournisseur industriel de matières premières",
        "client_nameable": False,
        "context": "Les prévisions d'approvisionnement étaient établies à dire d'expert. "
                   "L'erreur de prévision se payait directement en coûts de stockage et en "
                   "ruptures.",
        "solution": "Construction d'un modèle prédictif sur l'historique de commandes, la "
                    "saisonnalité et des variables externes, puis industrialisation et "
                    "restitution des prévisions dans un tableau de bord destiné aux acheteurs. "
                    "Chaque prévision est présentée avec les facteurs qui l'expliquent, pour "
                    "qu'un acheteur puisse la contester.",
        "outcome": "Des prévisions produites automatiquement et discutables par les acheteurs, "
                   "au lieu d'un chiffre d'expert non reproductible.",
        "technologies": ["Python", "scikit-learn", "apprentissage automatique",
                         "modèle prédictif", "prévision de la demande", "Power BI"],
        "year_start": 2022, "year_end": 2023, "duration_months": 9, "team_size": 4,
        "budget_band": "250 à 500 k€",
        "provenance": "public",
        "source_url": f"{SITE}/article/transforming-forecasting-with-ai-powered-dashboards",
    },
    {
        "title": "Intégration d'un SIRH international avec les paies locales",
        "service_line": "Data Integration",
        "sector": "Industrie manufacturière",
        "client_label": "Un groupe industriel présent dans onze pays",
        "client_nameable": False,
        "context": "Le déploiement de SAP SuccessFactors devait s'articuler avec sept systèmes "
                   "de paie locaux, un annuaire interne et l'outil de gestion des temps, sans "
                   "ressaisie et sans circulation de données de paie hors des pays concernés.",
        "solution": "Conception et mise en œuvre des flux temps réel et batch sous MuleSoft, "
                    "gestion des rejets et des reprises, supervision des échanges et "
                    "documentation des contrats d'interface.",
        "outcome": "Des flux RH et paie synchronisés en continu, avec une reprise explicite des "
                   "rejets plutôt qu'un rattrapage manuel en fin de mois.",
        "technologies": ["MuleSoft", "SAP SuccessFactors", "API management",
                         "intégration de données", "flux de données"],
        "year_start": 2022, "year_end": 2024, "duration_months": 16, "team_size": 6,
        "budget_band": "250 à 500 k€",
        "provenance": "public",
        "source_url": f"{SITE}/article/building-unified-hr-solution-seamless-employee-management",
    },
    {
        "title": "Plateforme de dépôt et agent conversationnel pour une agence publique",
        "service_line": "AI Development",
        "sector": "Administration publique",
        "client_label": "Une agence publique de propriété intellectuelle",
        "client_nameable": False,
        "context": "La procédure de dépôt générait un volume d'appels et de courriels que les "
                   "agents ne pouvaient plus absorber, pour des questions très majoritairement "
                   "répétitives et déjà traitées par les guides de procédure.",
        "solution": "Mise en place d'un agent conversationnel répondant à partir du corpus "
                    "réglementaire, rattachant chaque réponse à sa source, qualifiant la "
                    "demande et passant la main à un agent humain dès que la question sort du "
                    "cadre couvert.",
        "outcome": "Les demandes répétitives traitées sans intervention humaine, et une trace "
                   "de la source réglementaire sur chaque réponse donnée.",
        "technologies": ["agent conversationnel", "traitement du langage naturel", "Python",
                         "RAG", "LLM"],
        "year_start": 2023, "year_end": 2024, "duration_months": 10, "team_size": 4,
        "budget_band": "120 à 250 k€",
        "provenance": "public",
        "source_url": f"{SITE}/services",
    },
    # ── Extensions plausibles, non adossées à une page publiée ───────────────
    {
        "title": "Déploiement de Salesforce Service Cloud pour une maison de luxe",
        "service_line": "Salesforce Ecosystem",
        "sector": "Luxe et maroquinerie",
        "client_label": "Une maison de maroquinerie française",
        "client_nameable": False,
        "context": "Le service client était réparti sur quatre outils hérités d'acquisitions "
                   "successives, sans vision unifiée du porteur de commande.",
        "solution": "Déploiement de Service Cloud sur neuf pays, reprise de l'historique des "
                    "interactions, automatisation des parcours de réclamation et de réparation, "
                    "développements Apex là où la configuration ne suffisait pas.",
        "outcome": "Un dossier client unique consultable par les neuf pays, et des parcours de "
                   "réclamation suivis de bout en bout.",
        "technologies": ["Salesforce", "Service Cloud", "Apex", "Salesforce Flow", "Lightning"],
        "year_start": 2024, "year_end": 2025, "duration_months": 12, "team_size": 5,
        "budget_band": "250 à 500 k€",
        "provenance": "seed",
    },
    {
        "title": "Entrepôt de données et gouvernance pour un groupe de distribution",
        "service_line": "Data Platform",
        "sector": "Distribution spécialisée",
        "client_label": "Un groupe de distribution multi-enseignes",
        "client_nameable": False,
        "context": "Sept bases métier coexistaient sans référentiel commun, ce qui rendait tout "
                   "chiffre consolidé contestable en comité de direction.",
        "solution": "Entrepôt Snowflake en trois couches, reprise de l'historique sur cinq ans, "
                    "catalogue de données, propriétaires désignés, règles de qualité et "
                    "traçabilité des transformations. Transfert de compétences vers l'équipe "
                    "interne sur les six derniers mois.",
        "outcome": "Un chiffre consolidé unique et traçable jusqu'à sa source, et une équipe "
                   "interne autonome sur les transformations courantes.",
        "technologies": ["Snowflake", "dbt", "gouvernance des données", "qualité des données",
                         "entrepôt de données"],
        "year_start": 2023, "year_end": 2024, "duration_months": 14, "team_size": 6,
        "budget_band": "250 à 500 k€",
        "provenance": "seed",
    },
    {
        "title": "Industrialisation du décisionnel pour un groupe industriel",
        "service_line": "BI & Dashboarding",
        "sector": "Industrie manufacturière",
        "client_label": "Un groupe industriel français",
        "client_nameable": False,
        "context": "Une quarantaine de classeurs Excel servait de reporting de production, "
                   "chacun maintenu par une personne différente et sans aucune reprise possible "
                   "en cas d'absence.",
        "solution": "Reprise des règles de calcul dans une couche sémantique partagée, "
                    "construction des tableaux de bord sous Power BI, et formation des "
                    "utilisateurs métier à la création de leurs propres vues.",
        "outcome": "Un reporting de production qui ne dépend plus d'une personne, et des "
                   "utilisateurs métier autonomes sur leurs analyses.",
        "technologies": ["Power BI", "DAX", "couche sémantique", "SQL", "reporting décisionnel"],
        "year_start": 2022, "year_end": 2023, "duration_months": 7, "team_size": 3,
        "budget_band": "120 à 250 k€",
        "provenance": "seed",
    },
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    for index, ref in enumerate(REFERENCES, start=1):
        path = out / f"ref-{index:02d}.json"
        path.write_text(json.dumps(ref, ensure_ascii=False, indent=2), encoding="utf-8")

    publics = [r for r in REFERENCES if r["provenance"] == "public"]
    print(f"écrit      {out}")
    print(f"           {len(REFERENCES)} références, {len(publics)} adossées à une page publiée")
    print(f"           clients nommables : "
          f"{sum(1 for r in REFERENCES if r['client_nameable'])} sur {len(REFERENCES)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
