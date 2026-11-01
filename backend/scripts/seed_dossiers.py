"""Les cahiers des charges du corpus de démonstration.

Le flux `seed` portait un avis par consultation : titre, acheteur, montant, et
cinq cents caractères de contexte. C'est assez pour **scorer** un avis — et
c'est ce pour quoi ce corpus avait été écrit — mais pas pour en **produire un
dossier de réponse**. Sans exigences, la matrice de conformité affiche 0 %,
les technologies clés restent vides, et la proposition commerciale sort avec
trois slides creuses. Le générateur n'inventait rien : il n'avait rien.

Ce module ajoute la pièce manquante, celle qu'un acheteur publie à côté de
son avis.

**Pourquoi des phrases longues et répétitives.** L'extracteur ne retient un
passage que s'il dépasse 120 caractères et porte un marqueur d'obligation —
« doit », « exigé », « maîtrise », « profil », « certification ». Un tiret
suivi de trois mots ne produit aucune exigence, quelle que soit sa pertinence.
Les phrases sont donc composées, et non recopiées, par `exigence()` et
`profil()` : la forme est garantie, et seul le fond est écrit à la main.

**Pourquoi seulement sept consultations sur dix.** Les trois dernières —
toiture, mobilier, nettoyage — doivent être refusées par le verrou de domaine
métier. Leur donner un cahier des charges fourni rendrait le refus moins
probant, pas plus : ce qui doit être écarté doit l'être sur son objet.
"""

from __future__ import annotations

__all__ = ["DOSSIERS", "render_dossier"]


def exigence(obligation: str, technologies: list[str], controle: str) -> str:
    """Une exigence technique, sous une forme que l'extracteur reconnaît."""
    techs = ", ".join(technologies)
    return (
        f"Le titulaire doit assurer {obligation}. La maîtrise de {techs} est "
        f"exigée, et le candidat décrira précisément {controle}."
    )


def profil(role: str, annees: int, technologies: list[str], contexte: str) -> str:
    """Un profil attendu, sous la même forme."""
    techs = ", ".join(technologies)
    return (
        f"L'intervenant positionné comme {role} doit justifier d'au moins "
        f"{annees} ans d'expérience sur des missions comparables, avec une "
        f"maîtrise opérationnelle de {techs}. Une expérience {contexte} est "
        f"requise et sera appréciée sur références nommées."
    )


#: Un dossier par consultation du périmètre. Les technologies citées existent
#: toutes dans `config/technologies.yaml` : une exigence qui nomme un outil
#: inconnu du lexique ne produit aucun verrou, et le rapprochement perdrait
#: précisément ce qu'il sert à démontrer.
DOSSIERS: dict[str, dict] = {
    "CONS-2026-031": {
        "duree": "12 mois, reconductible une fois",
        "equipe": "3 à 5 consultants, dont un architecte de données à temps plein",
        "livrables": [
            "un entrepôt de données cible documenté, avec son modèle physique "
            "et ses règles d'alimentation",
            "un référentiel de définitions métier opposable entre directions",
            "le transfert de compétences vers l'équipe interne, attesté par "
            "une mise en autonomie sur les transformations courantes",
        ],
        "exigences": [
            exigence(
                "la conception et la construction d'un entrepôt de données "
                "alimenté par les systèmes de gestion, de vente et de "
                "logistique du groupe",
                ["Snowflake", "dbt", "SQL"],
                "la stratégie de modélisation retenue et la façon dont elle "
                "absorbe l'ajout d'une enseigne",
            ),
            exigence(
                "la mise en place d'une gouvernance des données couvrant la "
                "propriété, la qualité et la traçabilité jusqu'à la source",
                ["dbt", "SQL"],
                "les contrôles de qualité automatisés et leur restitution aux "
                "responsables métier",
            ),
        ],
        "profils": [
            profil(
                "architecte de données",
                7,
                ["Snowflake", "dbt", "SQL"],
                "de la construction d'un entrepôt multi-enseignes",
            ),
            profil(
                "ingénieur données",
                4,
                ["dbt", "SQL"],
                "de l'industrialisation de transformations versionnées",
            ),
        ],
    },
    "CONS-2026-034": {
        "duree": "8 mois",
        "equipe": "2 à 4 consultants",
        "livrables": [
            "un jeu d'indicateurs unique, défini et opposable entre directions",
            "une couche sémantique partagée, documentée indicateur par indicateur",
            "un reporting mensuel qui ne se reconstruit plus à la main",
        ],
        "exigences": [
            exigence(
                "la refonte complète du reporting décisionnel et la "
                "construction d'une couche sémantique commune aux directions "
                "commerciale, financière et logistique",
                ["Power BI", "DAX", "SQL"],
                "la méthode de réconciliation des définitions divergentes "
                "constatées entre directions",
            ),
            exigence(
                "la reprise des tableaux de bord existants et leur "
                "rationalisation, sans perte des historiques publiés",
                ["Power BI", "DAX"],
                "le dispositif de recette qui prouve l'équivalence des "
                "chiffres avant et après bascule",
            ),
        ],
        "profils": [
            profil(
                "consultant décisionnel",
                5,
                ["Power BI", "DAX", "SQL"],
                "de la modélisation dimensionnelle en environnement multi-direction",
            ),
        ],
    },
    "CONS-2026-038": {
        "duree": "10 mois",
        "equipe": "4 à 6 consultants",
        "livrables": [
            "une cartographie des flux entre SIRH, paie et comptabilité",
            "des interfaces documentées, versionnées et supervisées",
            "une reprise explicite des rejets, en lieu et place du rattrapage "
            "manuel de fin de mois",
        ],
        "exigences": [
            exigence(
                "l'urbanisation des flux entre le SIRH international et les "
                "paies locales des onze pays du groupe",
                ["MuleSoft", "SAP SuccessFactors", "API"],
                "le traitement des rejets et la reprise après incident, pays "
                "par pays",
            ),
            exigence(
                "la mise en supervision des interfaces, avec alerte sur écart "
                "et piste d'audit conservée",
                ["MuleSoft", "API"],
                "les indicateurs de supervision retenus et leur seuil "
                "de déclenchement",
            ),
        ],
        "profils": [
            profil(
                "intégrateur de flux",
                6,
                ["MuleSoft", "API"],
                "de l'intégration d'un SIRH avec des paies locales multiples",
            ),
            profil(
                "consultant SIRH",
                5,
                ["SAP SuccessFactors"],
                "d'un déploiement international",
            ),
        ],
    },
    "CONS-2026-041": {
        "duree": "9 mois",
        "equipe": "3 à 4 consultants",
        "livrables": [
            "un modèle prédictif de la demande, industrialisé et réentraînable",
            "un tableau de bord de prévision destiné aux acheteurs",
            "un protocole d'évaluation permettant de contester une prévision",
        ],
        "exigences": [
            exigence(
                "la construction d'un modèle prédictif exploitant "
                "l'historique de commandes, la saisonnalité et des variables "
                "externes",
                ["Python", "scikit-learn"],
                "la méthode d'évaluation retenue et le niveau d'erreur "
                "attendu par famille de produits",
            ),
            exigence(
                "l'industrialisation du modèle et la restitution des "
                "prévisions dans un tableau de bord destiné aux acheteurs",
                ["Python", "Power BI"],
                "la fréquence de réentraînement et le dispositif de "
                "surveillance de la dérive",
            ),
            exigence(
                "l'explicabilité des prévisions, de sorte qu'un acheteur "
                "puisse comprendre et contester un chiffre proposé",
                ["Python", "scikit-learn"],
                "la forme sous laquelle une prévision est justifiée auprès "
                "d'un utilisateur non statisticien",
            ),
        ],
        "profils": [
            profil(
                "data scientist",
                5,
                ["Python", "scikit-learn"],
                "de la mise en production d'un modèle de prévision",
            ),
            profil(
                "consultant décisionnel",
                4,
                ["Power BI"],
                "de la restitution de résultats statistiques à des acheteurs",
            ),
        ],
    },
    "CONS-2026-044": {
        "duree": "11 mois",
        "equipe": "4 à 6 consultants",
        "livrables": [
            "un dossier client unique consultable par les neuf pays",
            "des parcours de réclamation suivis de bout en bout",
            "la reprise de l'historique client, avec journal de rapprochement",
        ],
        "exigences": [
            exigence(
                "le déploiement de Salesforce Service Cloud pour les neuf "
                "pays de la maison, avec un dossier client unique",
                ["Salesforce", "Service Cloud", "Lightning"],
                "la stratégie de déploiement pays par pays et les arbitrages "
                "de personnalisation",
            ),
            exigence(
                "la reprise de l'historique client depuis les outils "
                "existants, sans perte de piste d'audit",
                ["Salesforce", "Apex"],
                "la méthode de rapprochement des doublons et le traitement "
                "des cas non résolus",
            ),
            exigence(
                "l'automatisation des parcours de réclamation et leur suivi "
                "jusqu'à la clôture",
                ["Salesforce Flow", "Apex"],
                "les règles d'escalade et leur paramétrage par pays",
            ),
        ],
        "profils": [
            profil(
                "consultant Salesforce",
                6,
                ["Salesforce", "Service Cloud", "Apex"],
                "d'un déploiement multi-pays dans la distribution ou le luxe",
            ),
            profil(
                "développeur Salesforce",
                4,
                ["Apex", "Salesforce Flow"],
                "de la reprise de données à volume",
            ),
        ],
    },
    "CONS-2026-047": {
        "duree": "14 mois",
        "equipe": "5 à 7 consultants",
        "livrables": [
            "un référentiel client unique, servant le marketing et le service client",
            "des règles de résolution d'identité documentées et auditables",
            "un registre des traitements conforme au RGPD",
        ],
        "exigences": [
            exigence(
                "la construction d'une plateforme d'unification de la donnée "
                "client couvrant les canaux magasin, web et service client",
                ["Snowflake", "Talend", "SQL"],
                "les règles de résolution d'identité et le traitement des "
                "rapprochements incertains",
            ),
            exigence(
                "la conformité au RGPD de l'ensemble des traitements, y "
                "compris l'exercice des droits des personnes",
                ["RGPD"],
                "le délai de traitement d'une demande d'effacement et sa "
                "propagation aux systèmes aval",
            ),
        ],
        "profils": [
            profil(
                "architecte de données",
                7,
                ["Snowflake", "Talend"],
                "de la construction d'un référentiel client unique",
            ),
            profil(
                "référent conformité",
                5,
                ["RGPD"],
                "de la mise en conformité d'un référentiel de données personnelles",
            ),
        ],
    },
    "CONS-2026-052": {
        "duree": "7 mois",
        "equipe": "3 à 4 consultants",
        "livrables": [
            "un agent conversationnel traitant les demandes répétitives des déposants",
            "une trace de la source réglementaire sur chaque réponse donnée",
            "un dispositif de reprise par un agent humain sur demande",
        ],
        "exigences": [
            exigence(
                "la réalisation d'un agent conversationnel capable de traiter "
                "les demandes répétitives des déposants sans intervention "
                "humaine",
                ["Python", "LLM", "RAG"],
                "le périmètre des questions traitées et la règle de passage à "
                "un agent humain",
            ),
            exigence(
                "la citation systématique de la source réglementaire "
                "appuyant chaque réponse délivrée",
                ["RAG", "traitement du langage naturel"],
                "le dispositif empêchant une réponse non adossée à un texte",
            ),
        ],
        "profils": [
            profil(
                "ingénieur en traitement du langage naturel",
                5,
                ["Python", "LLM", "RAG"],
                "de la mise en service d'un agent adossé à un corpus réglementaire",
            ),
        ],
    },
}


def render_dossier(ref: str) -> str:
    """Le cahier des charges d'une consultation, en paragraphes.

    Renvoie une chaîne vide pour une consultation hors périmètre : elle n'a
    pas de dossier, et c'est voulu.
    """
    dossier = DOSSIERS.get(ref)
    if dossier is None:
        return ""

    blocs: list[str] = []

    livrables = " ".join(f"Le titulaire livrera {item}." for item in dossier["livrables"])
    blocs.append(f"Périmètre et livrables attendus. {livrables}")

    blocs.append("Exigences techniques. " + " ".join(dossier["exigences"]))
    blocs.append("Profil des intervenants. " + " ".join(dossier["profils"]))

    blocs.append(
        f"Modalités d'exécution. La prestation est prévue pour une durée de "
        f"{dossier['duree']}. L'équipe attendue est de {dossier['equipe']}. "
        f"Le candidat doit préciser la composition nominative de son équipe "
        f"et joindre les curriculum vitae correspondants."
    )

    return "\n\n".join(blocs)
