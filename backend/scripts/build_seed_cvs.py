"""Build the OliveBid demonstration CV base.

Fourteen consultant profiles covering OliveSoft's five service lines, plus two
that exist to be refused. Written as HTML because the upload validator accepts
it and because one `<p>` becomes one line in the extracted text, which is the
unit the career-timeline parser reads.

**The layout is not a style choice — it is measured.** `extract_structure`
anchors on date ranges and reads the lines around them, so three constraints
decide the shape of every entry below:

1. The EMPLOYER goes on the line immediately ABOVE the date range. `_assign`
   only ever sees the two lines bracketing the dates; an employer placed under
   the job title is out of reach, and the field then fills itself with the
   PREVIOUS entry's company. Measured on a first draft: every `employeur` was
   off by one position.

2. The DEGREE and its YEAR go on the SAME line, with the school below. With the
   year on its own line, `_read_education` takes that line as the school and
   returns `etablissement="2017 - 2019"`.

3. The degree must be worded in a form the criteria extractor recognises.
   "Master 2 Informatique", "Diplôme d'ingénieur", "Master of Science" and
   "MBA" are; a bare "Master Informatique Décisionnelle" is NOT — the extractor
   is hardened against "Master Service Agreement" and wants a qualifier. A
   wording it does not know yields a CV with an empty education section and no
   error anywhere.

EVERYTHING HERE IS FABRICATED: the people, the employers and the dates. The
skills are real market vocabulary, drawn from the stack OliveSoft publishes, so
the matching is exercised on the words a genuine consultation would use.

Run from ``backend/``::

    python scripts/build_seed_cvs.py
"""

from __future__ import annotations

import argparse
import unicodedata
from pathlib import Path

DEFAULT_OUT = Path("data/seed/cvs")


def _slug(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return plain.lower().replace(" ", "-").replace("'", "")


#: Each experience is (employer, period, role, missions). Order matters — see
#: the module docstring.
PROFILS = [
    {
        "nom": "Camille Rouvier",
        "titre": "Consultante Business Intelligence",
        "ligne": "BI & Dashboarding",
        "competences": "Power BI, Tableau Software, Qlik Sense, DAX, SQL, Snowflake, "
                       "modélisation dimensionnelle, couche sémantique, DirectQuery",
        "experiences": [
            ("Cabinet Harwell Data", "Janvier 2022 - aujourd'hui", "Consultante Business Intelligence",
             "Conception et industrialisation de tableaux de bord Power BI pour les directions "
             "commerciale et logistique. Définition des indicateurs avec les métiers, construction "
             "d'une couche sémantique partagée, optimisation des modèles sur quarante millions de lignes."),
            ("Groupe Mirabeau Retail", "Septembre 2019 - Décembre 2021", "Analyste décisionnel",
             "Refonte du reporting mensuel, migration des classeurs Excel vers Power BI, "
             "formation de soixante utilisateurs métier à l'autonomie sur leurs propres vues."),
        ],
        "formation": ("Master 2 Informatique Décisionnelle — 2019", "Université de Lyon"),
        "langues": "Français (langue maternelle), Anglais (courant)",
        "certifications": "Microsoft Certified: Power BI Data Analyst Associate",
    },
    {
        "nom": "Yanis Belkacem",
        "titre": "Consultant Data Engineer",
        "ligne": "Data Integration",
        "competences": "Talend, MuleSoft, Apache Kafka, SSIS, Python, SQL, API management, "
                       "ETL, ELT, Azure Data Factory, supervision des flux",
        "experiences": [
            ("Opsilane Consulting", "Mars 2021 - aujourd'hui", "Consultant Data Engineer",
             "Conception de flux d'intégration temps réel et batch entre un SIRH et sept systèmes "
             "de paie locaux. Gestion des rejets et des reprises, supervision des échanges, "
             "documentation des contrats d'interface."),
            ("Vectia Services", "Octobre 2018 - Février 2021", "Développeur d'intégration",
             "Développement de chaînes ETL sous Talend pour un distributeur, reprise d'historique "
             "sur cinq ans, mise en place des contrôles de qualité à l'entrée de l'entrepôt."),
        ],
        "formation": ("Diplôme d'ingénieur en informatique — 2018", "INSA Toulouse"),
        "langues": "Français (langue maternelle), Anglais (professionnel), Arabe (courant)",
        "certifications": "Talend Data Integration Developer",
    },
    {
        "nom": "Léa Fontanier",
        "titre": "Architecte Data Platform",
        "ligne": "Data Platform",
        "competences": "Snowflake, Databricks, dbt, Apache Spark, Delta Lake, Azure Synapse, "
                       "BigQuery, gouvernance des données, qualité des données, modélisation en couches",
        "experiences": [
            ("Thalweg Data", "Juin 2020 - aujourd'hui", "Architecte Data Platform",
             "Conception d'un entrepôt de données Snowflake en trois couches pour un groupe de "
             "distribution. Définition du catalogue, des propriétaires de données et des règles "
             "de qualité, puis transfert de compétences vers l'équipe interne."),
            ("Numerance", "Janvier 2017 - Mai 2020", "Ingénieure données",
             "Migration d'un entrepôt on-premise vers le cloud, industrialisation des "
             "transformations avec dbt, mise en place de la traçabilité des traitements."),
        ],
        "formation": ("Master of Science in Data Engineering — 2016", "Télécom Paris"),
        "langues": "Français (langue maternelle), Anglais (courant)",
        "certifications": "SnowPro Core Certification",
    },
    {
        "nom": "Thomas Vaugirard",
        "titre": "Data Scientist",
        "ligne": "AI Development",
        "competences": "Python, scikit-learn, PyTorch, apprentissage automatique, modèle prédictif, "
                       "prévision de la demande, séries temporelles, MLflow, SQL",
        "experiences": [
            ("Institut Berlioz Analytics", "Avril 2021 - aujourd'hui", "Data Scientist",
             "Construction d'un modèle de prévision de la demande exploitant l'historique de "
             "commandes, la saisonnalité et des variables externes. Industrialisation du modèle "
             "et restitution des prévisions dans un tableau de bord destiné aux acheteurs."),
            ("Delmare Conseil", "Septembre 2018 - Mars 2021", "Analyste de données",
             "Analyse prédictive sur la rotation des stocks, construction des jeux "
             "d'entraînement, évaluation des modèles et présentation des résultats aux métiers."),
        ],
        "formation": ("Master 2 Statistiques et Apprentissage — 2018", "Université Paris-Saclay"),
        "langues": "Français (langue maternelle), Anglais (courant), Espagnol (notions)",
        "certifications": "",
    },
    {
        "nom": "Nadia Chaabane",
        "titre": "Consultante Salesforce",
        "ligne": "Salesforce Ecosystem",
        "competences": "Salesforce, Sales Cloud, Service Cloud, Apex, Salesforce Flow, Lightning, "
                       "intégration CRM, reprise de données, conduite du changement",
        "experiences": [
            ("Altair CRM Partners", "Février 2021 - aujourd'hui", "Consultante Salesforce",
             "Déploiement de Service Cloud sur neuf pays pour une maison de maroquinerie. "
             "Paramétrage, développements Apex là où la configuration ne suffisait pas, reprise "
             "de l'historique des interactions, accompagnement de cent vingt conseillers."),
            ("Groupe Sorelle", "Mai 2018 - Janvier 2021", "Administratrice CRM",
             "Administration quotidienne de Sales Cloud, automatisation des parcours "
             "commerciaux avec Flow, formation des nouveaux utilisateurs."),
        ],
        "formation": ("Master 2 Systèmes d'Information — 2018", "Université de Tunis El Manar"),
        "langues": "Français (langue maternelle), Arabe (langue maternelle), Anglais (courant)",
        "certifications": "Salesforce Certified Administrator, Salesforce Certified Platform Developer I",
    },
    {
        "nom": "Hugo Marsalet",
        "titre": "Ingénieur IA générative",
        "ligne": "AI Development",
        "competences": "LLM, RAG, agent conversationnel, Python, LangChain, embeddings, "
                       "bases vectorielles, traitement du langage naturel, évaluation de modèles",
        "experiences": [
            ("Kestrel AI Lab", "Août 2022 - aujourd'hui", "Ingénieur IA générative",
             "Mise en place d'un agent conversationnel répondant à partir d'un corpus "
             "réglementaire, avec rattachement systématique de chaque réponse à sa source et "
             "passage de relais à un agent humain hors du périmètre couvert."),
            ("Numerance", "Octobre 2020 - Juillet 2022", "Ingénieur apprentissage automatique",
             "Classification automatique de documents entrants, mise en production des modèles "
             "et suivi de leur dérive dans le temps."),
        ],
        "formation": ("Master 2 Intelligence Artificielle — 2020", "Sorbonne Université"),
        "langues": "Français (langue maternelle), Anglais (courant)",
        "certifications": "",
    },
    {
        "nom": "Sarra Jendoubi",
        "titre": "Consultante décisionnelle",
        "ligne": "BI & Dashboarding",
        "competences": "Qlik Sense, Power BI, Looker Studio, SQL, reporting décisionnel, "
                       "pilotage de la performance, définition d'indicateurs",
        "experiences": [
            ("Meridian Pilotage", "Septembre 2021 - aujourd'hui", "Consultante décisionnelle",
             "Cadrage des indicateurs avec les directions métier puis construction des tableaux "
             "de bord sous Qlik Sense. Reprise d'un reporting manuel qui produisait des écarts "
             "entre directions."),
            ("Cabinet Harwell Data", "Juin 2019 - Août 2021", "Analyste décisionnelle",
             "Production des états mensuels, automatisation des extractions, accompagnement "
             "des utilisateurs sur l'interprétation des indicateurs."),
        ],
        "formation": ("Master 2 Business Intelligence — 2019", "Université de Sfax"),
        "langues": "Français (langue maternelle), Arabe (langue maternelle), Anglais (professionnel)",
        "certifications": "Qlik Sense Business Analyst",
    },
    {
        "nom": "Pierre Delaunay",
        "titre": "Consultant intégration de données",
        "ligne": "Data Integration",
        "competences": "Boomi, Workato, SSIS, n8n, REST, webhooks, API management, "
                       "interopérabilité, urbanisation du système d'information",
        "experiences": [
            ("Opsilane Consulting", "Janvier 2020 - aujourd'hui", "Consultant intégration de données",
             "Urbanisation des échanges entre un ERP, un outil de gestion des temps et un "
             "annuaire interne. Choix de la plateforme d'intégration au regard des volumes et "
             "des contraintes de confidentialité."),
            ("Vectia Services", "Mars 2016 - Décembre 2019", "Développeur applicatif",
             "Développement de connecteurs sur mesure et de services REST, reprise des flux "
             "hérités d'une acquisition."),
        ],
        "formation": ("Diplôme d'ingénieur en systèmes d'information — 2015", "UTC Compiègne"),
        "langues": "Français (langue maternelle), Anglais (professionnel)",
        "certifications": "Dell Boomi Professional Developer",
    },
    {
        "nom": "Inès Tazi",
        "titre": "Ingénieure Cloud Data",
        "ligne": "Data Platform",
        "competences": "Azure Synapse, BigQuery, Google Cloud Platform, Microsoft Azure, "
                       "Terraform, data lake, gouvernance des données, sécurité des données",
        "experiences": [
            ("Thalweg Data", "Novembre 2021 - aujourd'hui", "Ingénieure Cloud Data",
             "Construction d'un lac de données sur Azure, automatisation du provisionnement par "
             "Terraform, cloisonnement des accès par domaine métier et journalisation des usages."),
            ("Delmare Conseil", "Février 2019 - Octobre 2021", "Ingénieure données",
             "Migration de traitements batch vers le cloud, réduction des temps de "
             "rafraîchissement et mise en place de la supervision."),
        ],
        "formation": ("Master of Science in Cloud Computing — 2018", "EPITA"),
        "langues": "Français (langue maternelle), Arabe (courant), Anglais (courant)",
        "certifications": "Microsoft Certified: Azure Data Engineer Associate",
    },
    {
        "nom": "Antoine Révillon",
        "titre": "Chef de projet data",
        "ligne": "transverse",
        "competences": "pilotage de projet, cadrage, gouvernance, animation d'ateliers métier, "
                       "conduite du changement, Power BI, SQL",
        "experiences": [
            ("Meridian Pilotage", "Mai 2019 - aujourd'hui", "Chef de projet data",
             "Pilotage de projets d'entrepôt de données et de refonte décisionnelle, de "
             "l'avant-vente à la recette. Animation des ateliers de cadrage et arbitrage du "
             "périmètre avec les directions métier."),
            ("Groupe Mirabeau Retail", "Janvier 2015 - Avril 2019", "Responsable applicatif",
             "Gestion du portefeuille applicatif décisionnel, coordination des prestataires, "
             "suivi budgétaire."),
        ],
        "formation": ("MBA Management des Systèmes d'Information — 2014", "IAE Lyon"),
        "langues": "Français (langue maternelle), Anglais (professionnel)",
        "certifications": "PRINCE2 Foundation",
    },
    {
        "nom": "Mélanie Ferrand",
        "titre": "Consultante Marketing Cloud",
        "ligne": "Salesforce Ecosystem",
        "competences": "Marketing Cloud, Commerce Cloud, Salesforce, parcours client, "
                       "segmentation, RGPD, gestion du consentement, SQL",
        "experiences": [
            ("Altair CRM Partners", "Juillet 2021 - aujourd'hui", "Consultante Marketing Cloud",
             "Mise en place des parcours relationnels pour une enseigne de mode, segmentation "
             "des audiences, gestion du consentement et du droit à l'effacement."),
            ("Enseigne Lumen Mode", "Septembre 2017 - Juin 2021", "Chargée de CRM",
             "Pilotage des campagnes, analyse des performances par segment, coordination avec "
             "les équipes e-commerce et magasin."),
        ],
        "formation": ("Master 2 Marketing Digital — 2017", "Université de Bordeaux"),
        "langues": "Français (langue maternelle), Anglais (courant)",
        "certifications": "Salesforce Certified Marketing Cloud Email Specialist",
    },
    {
        "nom": "Karim Bouaziz",
        "titre": "Consultant gouvernance et qualité des données",
        "ligne": "Data Platform",
        "competences": "gouvernance des données, qualité des données, référentiel client unique, "
                       "résolution d'identité, plateforme de données clients, RGPD, catalogage",
        "experiences": [
            ("Thalweg Data", "Mars 2022 - aujourd'hui", "Consultant gouvernance des données",
             "Construction d'un référentiel client unique pour une enseigne de mode : collecte "
             "des flux, résolution d'identité entre site marchand, fidélité et caisses magasin, "
             "exposition vers les outils d'activation."),
            ("Numerance", "Avril 2019 - Février 2022", "Analyste qualité des données",
             "Définition des règles de qualité, mise en place des indicateurs de complétude et "
             "de doublons, animation du comité de gouvernance."),
        ],
        "formation": ("Master 2 Systèmes d'Information — 2019", "Université de Tunis"),
        "langues": "Arabe (langue maternelle), Français (courant), Anglais (professionnel)",
        "certifications": "",
    },
    # ── Hors périmètre. Ils existent pour être refusés par le matching. ──────
    {
        "nom": "Brigitte Lemoine",
        "titre": "Comptable générale",
        "ligne": "(hors périmètre)",
        "competences": "comptabilité générale, révision des comptes, liasse fiscale, TVA, "
                       "Sage 100, paie, rapprochements bancaires",
        "experiences": [
            ("Cabinet Verneuil & Associés", "Janvier 2018 - aujourd'hui", "Comptable générale",
             "Tenue de la comptabilité de douze dossiers clients, établissement des liasses "
             "fiscales, déclarations de TVA et révision des comptes annuels."),
            ("Société Grandet", "Juin 2012 - Décembre 2017", "Assistante comptable",
             "Saisie des factures, rapprochements bancaires et préparation des éléments de paie."),
        ],
        "formation": ("Diplôme de Comptabilité et de Gestion — 2012", "CNAM Paris"),
        "langues": "Français (langue maternelle)",
        "certifications": "",
    },
    {
        "nom": "Olivier Tancrède",
        "titre": "Ingénieur génie civil",
        "ligne": "(hors périmètre)",
        "competences": "génie civil, structures béton, étanchéité, charpente, suivi de chantier, "
                       "métrés, AutoCAD, normes parasismiques",
        "experiences": [
            ("Bureau d'études Carnot", "Septembre 2016 - aujourd'hui", "Ingénieur structures",
             "Dimensionnement de structures béton et métal, études d'exécution, suivi de "
             "chantier et réception des ouvrages."),
            ("Entreprise Rouvillon", "Mars 2011 - Août 2016", "Conducteur de travaux",
             "Pilotage de chantiers de réhabilitation, coordination des corps d'état et "
             "suivi des plannings."),
        ],
        "formation": ("Diplôme d'ingénieur en génie civil — 2010", "ESTP Paris"),
        "langues": "Français (langue maternelle), Anglais (notions)",
        "certifications": "",
    },
]


def _html(p: dict) -> str:
    out = [
        "<!DOCTYPE html>",
        # The <title> is prepended to the extracted text, so it must be the
        # person's name. With a literal "CV" there, the name detector read
        # "CV" as the first line and produced display_name="CV Karim Bouaziz
        # Consultant gouvernance et qualité des" — which the deck then printed
        # on a slide as somebody's name.
        f'<html lang="fr"><head><meta charset="utf-8">'
        f'<title>{p["nom"]}</title></head>',
        "<body>",
        # A letterhead, and it is load-bearing. `extract_identity` only looks
        # for a person's name BEHIND one — measured on 344 CVs, without that
        # structural rule the detector called "DANCE EDUCATOR" a name. Without
        # a letterhead these profiles came back with display_name=None and the
        # deck printed the CV listing label where a consultant's name belongs.
        # A company CV carries one anyway.
        "<p>OliveSoft · 42 rue de Maubeuge · 75009 Paris · www.olivesoft.fr</p>",
        # The name is NOT repeated here. The <title> above already becomes the
        # first line of the extracted text, and printing it twice produced
        # headline="Karim Bouaziz Karim Bouaziz Consultant gouvernance" — the
        # detector reading two lines as one name. One name, then the role, is
        # also the shape of a real CV.
        f"<p>{p['titre']}</p>",
        "",
        "<p>COMPÉTENCES</p>",
        f"<p>{p['competences']}</p>",
        "",
        "<p>EXPÉRIENCES PROFESSIONNELLES</p>",
    ]
    for employeur, periode, poste, missions in p["experiences"]:
        # Employer ABOVE the dates: `_assign` reads only the two bracketing
        # lines. See the module docstring.
        out += ["", f"<p>{employeur}</p>", f"<p>{periode}</p>", f"<p>{poste}</p>",
                f"<p>{missions}</p>"]
    diplome, ecole = p["formation"]
    # Degree and year on ONE line, school below.
    out += ["", "<p>FORMATION</p>", f"<p>{diplome}</p>", f"<p>{ecole}</p>",
            "", "<p>LANGUES</p>", f"<p>{p['langues']}</p>"]
    if p["certifications"]:
        out += ["", "<p>CERTIFICATIONS</p>", f"<p>{p['certifications']}</p>"]
    out += ["</body>", "</html>", ""]
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    for p in PROFILS:
        (out / f"{_slug(p['nom'])}.html").write_text(_html(p), encoding="utf-8")

    dedans = [p for p in PROFILS if not p["ligne"].startswith("(")]
    print(f"écrit      {out}")
    print(f"           {len(PROFILS)} CV, {len(dedans)} dans le périmètre, "
          f"{len(PROFILS) - len(dedans)} à refuser")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
