# OliveBid

**Veille d'appels d'offres et génération de propositions commerciales.**
Soumission au challenge technique **CSTAM 3.0 × OliveSoft** — *Automated RFP
Intelligence & Commercial Proposal Generation System*.

De la détection d'un avis sur un portail jusqu'au dossier de réponse — CV
adaptés, matrice de conformité, lettre d'accompagnement, proposition
commerciale — avec une validation humaine avant que le moindre document ne
sorte.

---

## Démarrer en cinq commandes

> **Rien à payer, aucune clé d'API, aucun compte.** La plateforme est conçue
> pour fonctionner entièrement sans modèle de langage ; une clé change la
> qualité de la rédaction, jamais la disponibilité. Les détails sont plus bas,
> section [Sans aucune clé d'API](#sans-aucune-clé-dapi).

```bash
git clone <url-du-dépôt> CSTAM && cd CSTAM

cp .env.example .env                        # les valeurs par défaut suffisent
python backend/scripts/fetch_models.py      # 536 Mo, une seule fois
docker compose up -d                        # treize conteneurs
bash backend/scripts/preflight.sh           # vérifie que tout répond
python backend/scripts/bootstrap_demo.py    # charge le jeu de démonstration
```

Sous Windows, remplacer `preflight.sh` par `backend\scripts\preflight.cmd`.

Puis ouvrir **<http://localhost:3000>**.

La racine affiche la page d'accueil — le logo OliveSoft en volume et les
chiffres réels du corpus. Le bouton *Entrer dans la plateforme* mène au
tableau de bord, à `/tableau-de-bord`. Revenir sur `localhost:3000` réaffiche
l'accueil : il n'y a rien à vider pour recommencer une démonstration, et le
logo de la barre latérale y ramène depuis n'importe quel écran.

### Prérequis

| Outil | Version | Pourquoi |
|---|---|---|
| **Docker Desktop** | récent | toute la pile tourne en conteneurs |
| **Python** | 3.10+ | téléchargement des modèles, outils opérateur, tests |
| **Git** | — | — |
| **Node** | 18+ | seulement pour développer le frontend |

Sous Windows, Docker Desktop doit utiliser le backend **WSL 2**. Prévoir
**8 Go de RAM** disponibles : la pile en consomme environ 5, et le modèle
d'embedding 1,5 de plus.

### Ce que fait chaque étape

**`cp .env.example .env`** — le fichier vit à la **racine**, à côté de
`docker-compose.yml`. Les valeurs par défaut suffisent pour tout faire
tourner ; aucune n'est à remplir pour démarrer.

**`python backend/scripts/fetch_models.py`** — 536 Mo de poids ONNX, en deux
modèles. Des binaires de cette taille n'ont rien à faire dans un historique
git. Le script est idempotent, et écrit dans un fichier temporaire avant de
renommer : un téléchargement interrompu ne laisse pas un modèle tronqué qui se
charge et produit n'importe quoi. Les conteneurs les lisent par un montage en
lecture seule — un seul téléchargement sert toute la pile.

Sans eux, l'ingestion, le scoring et les notifications fonctionnent
normalement ; seul le rapprochement CV / appel d'offres est indisponible.

**`docker compose up -d`** — treize conteneurs. Les migrations s'appliquent
toutes seules. Le conteneur `migrate` finit en `Exited (0)` : c'est un travail
ponctuel, pas un service tombé.

| Rôle | Services |
|---|---|
| Données | PostgreSQL, Redis, MinIO, Qdrant |
| Application | API, frontend |
| Traitement | `worker-pipeline`, `worker-scraping`, `worker-support`, `worker-ai`, `beat` |
| Utilitaires | Mailpit |

**`preflight`** — ne pas sauter cette étape. Docker Desktop sous Windows perd
par intermittence la redirection d'un port publié : le conteneur reste
« healthy » et le navigateur reçoit une réponse vide. Le script teste chaque
URL comme le ferait un navigateur, et redémarre ce qui ne répond pas.

### Les adresses

| | URL | Identifiants |
|---|---|---|
| **Interface** | <http://localhost:3000> | — |
| API + documentation testable | <http://localhost:8000/docs> | — |
| Emails de notification | <http://localhost:8025> | — |
| Fichiers stockés (MinIO) | <http://localhost:9001> | `minioadmin` / `minioadmin` |
| Index vectoriel (Qdrant) | <http://localhost:6333/dashboard> | aucune |

> Les identifiants MinIO sont ceux par défaut et Qdrant n'a **aucune
> authentification**. Acceptable en local, inacceptable en production — à
> durcir avant tout déploiement.

---

## Que regarder en premier

Après `bootstrap_demo.py`, la base contient **10 appels d'offres, 14 CV,
8 références projets et 5 gabarits**. Il y a donc de quoi travailler
immédiatement, sans réseau et sans clé.

Aucun dossier n'est constitué, et c'est délibéré : figer une sélection est un
acte humain, et aucun script ne doit le faire à votre place. Le parcours
ci-dessous le traverse — c'est l'étape 4.

Un parcours de dix minutes, dans l'ordre du produit :

| # | Écran | Ce qu'il montre |
|---|---|---|
| 1 | **Tableau de bord** | Les quatre phases avec leurs compteurs réels, et la complétude du corpus — ce qui manque, pas seulement ce qui est là |
| 2 | **Appels d'offres** | Ouvrir un avis : score global et détail critère par critère. Ouvrir un avis « hors périmètre » : la raison est nommée |
| 3 | **Appels d'offres → Classer les profils** | Les 14 CV rapprochés des exigences, chacun avec ses points d'appui. À essayer aussi sur un avis hors domaine : aucun profil n'est retenu, et c'est le bon résultat |
| 4 | **Figer une sélection**, depuis ce classement | Décider candidat par candidat, puis valider. Un candidat laissé sans décision le reste : « non retenu » n'est pas « refusé » |
| 5 | **Sélections & documents → produire** | CV adaptés, matrice de conformité, lettre, proposition commerciale. **Ouvrir les fichiers** : c'est là que tout se joue |
| 6 | **Références projets** | Le troisième corpus : ce que l'entreprise a déjà livré, rappelé par similarité avec la consultation |
| 7 | **Clés d'API** | Coller ses propres clés ; la plateforme bascule dessus sans redémarrage |
| 8 | **Administration** | Pondérations de scoring, doublons, journal d'audit |

Un protocole de recette complet, écran par écran, est décrit dans
[`backend/docs/recette.md`](backend/docs/recette.md).

---

## Sans aucune clé d'API

C'est la propriété que la plateforme protège partout, et la plus simple à
vérifier : **débrancher le modèle et produire un dossier complet.** Tout sort.

| Fonction | Avec un modèle | Sans modèle |
|---|---|---|
| Collecte, déduplication, extraction, OCR | identique | identique |
| Scoring et explication | identique | identique |
| Rapprochement CV / exigences | identique | identique — il repose sur un encodeur local, pas sur un LLM |
| CV adapté, matrice, lettre, proposition | prose reformulée | prose déterministe, tirée des mêmes données |
| Édition d'une slide par prompt | disponible | **seule fonction indisponible** — elle le dit, et conserve le texte d'origine |
| Agent de recherche prospect | disponible | indisponible — un agent choisit ses actions, il n'y a pas de version sans modèle |

Un service tiers absent dégrade une capacité, jamais la disponibilité.

### Fournir ses propres clés

Deux chemins, au choix :

**Par l'interface** — écran **Clés d'API**. Trois usages séparés : le modèle de
la plateforme, l'agent de recherche, la recherche web. Les clés sont chiffrées
en base et ne sont jamais réaffichées ; seuls les quatre derniers caractères
restent visibles. C'est le chemin recommandé : rien à redémarrer.

Le chiffrement exige une clé de chiffrement dans l'environnement :

```ini
SMARTTENDER_SECURITY__ENCRYPTION_KEY=   # python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

**Par le `.env`** — pour un déploiement où personne ne passe par l'écran :

```ini
# Le nom de la variable dit « mistral » pour des raisons historiques ; elle
# porte la clé de n'importe quel fournisseur compatible OpenAI, et `BASE_URL`
# décide duquel.
SMARTTENDER_LLM__MISTRAL_API_KEY=
SMARTTENDER_LLM__BASE_URL=https://openrouter.ai/api/v1
SMARTTENDER_LLM__MODEL=
SMARTTENDER_LLM__SCOPE=tenders            # off | tenders | tenders_and_cvs

SMARTTENDER_AGENT__API_KEY=
SMARTTENDER_AGENT__BASE_URL=
SMARTTENDER_AGENT__MODEL=
SMARTTENDER_AGENT__SEARCH_API_KEY=        # Tavily ou Brave
```

L'ordre de résolution est : **clé enregistrée en base → variable
d'environnement → aucune**. Une clé collée dans l'interface prend donc le pas
sur le fichier, sans redémarrage.

### Ce qui part sur le réseau, et ce qui n'en part pas

`SMARTTENDER_LLM__SCOPE` porte une décision, pas un réglage :

| Valeur | Ce qui peut partir |
|---|---|
| `off` | rien |
| `tenders` | les avis, qui sont des documents publics |
| `tenders_and_cvs` | les avis et les CV |

Dans **tous** les cas, le texte est caviardé avant l'envoi : noms, courriels,
téléphones, adresses, profils sociaux, dates de naissance et numéros
d'identité sont remplacés par des marqueurs typés. Les technologies et les
montants sont préservés — une anonymisation qui mange les compétences produit
un CV que plus personne ne peut rapprocher de quoi que ce soit.

---

## Les sources

| Source | État | Remarque |
|---|---|---|
| `seed` | opérationnelle | Jeu de démonstration embarqué, sans réseau. C'est elle qui alimente les 14 avis livrés |
| `tuneps` | opérationnelle | Marchés publics tunisiens, portail public, pilotage par navigateur |
| `j360` | identifiants non configurés | **Volontaire.** Abonnement payant appartenant au commanditaire précédent ; il doit rester non configuré |

Une collecte TUNEPS interroge le portail **une fois par mot-clé**, une
trentaine de secondes pièce. Elle est bornée à 330 s : au-delà elle s'arrête
d'elle-même, conserve ce qu'elle a trouvé et s'annonce **partielle** plutôt que
terminée. Décocher des lignes de service est le moyen le plus direct d'aller
plus vite. Le bouton *Arrêter* interrompt une collecte en cours.

---

## Travailler sur le code

### Tests

```bash
cd backend
make install        # environnement virtuel + dépendances
make test           # 750 tests, aucune infrastructure requise, ~15 s
make check          # lint + tests — à lancer avant de pousser
make connectors     # quelles sources sont exécutables, et pourquoi pas
```

La suite ne demande **ni Docker, ni réseau, ni base de données, ni clé d'API**.
Une suite qui exige docker-compose est une suite que les gens cessent de
lancer ; une suite qui appelle une API payante est une suite qu'on désactive au
premier quota dépassé.

Dans un conteneur, monter les tests là où le code les attend — sinon les
connecteurs de test ne trouvent pas leurs fixtures et sept tests échouent pour
une raison qui n'a rien à voir avec le code :

```bash
docker compose run --rm --no-deps -e SMARTTENDER_ENV=test \
  -v "$PWD/backend/tests:/app/tests:ro" worker-ai \
  python -m pytest /app/tests -q
```

### Reconstruire après modification

```bash
docker compose build api worker-pipeline worker-scraping worker-support worker-ai
docker compose up -d
```

Attention : `worker-scraping` utilise l'image **`cstam/ingestion:browser`**,
qui embarque Chromium, et non `:local`. Reconstruire `api` seul ne met pas à
jour le worker de collecte.

Le frontend :

```bash
cd frontend
npm install && npm run dev        # développement, port 5173
docker compose build frontend     # pour la pile
```

### Les branches

On développe sur sa branche, on intègre `main` régulièrement, et on ne
fusionne qu'une fois les tests verts.

```bash
git checkout -b <prénom>
git add -A && git commit -m "…"
git push -u origin <prénom>
```

---

## Quand quelque chose ne va pas

### Page blanche après une reconstruction du frontend

`Ctrl+Shift+R`. Le navigateur garde l'ancienne page, qui nomme un bundle dont
l'empreinte a changé, et réclame un fichier qui n'existe plus.

### Docker répond 500 sur toutes ses routes

La VM WSL est engorgée. Redémarrer Docker Desktop ne suffit pas :

```powershell
wsl --shutdown
```

Puis rouvrir Docker Desktop. Vérifier `vmmemWSL` dans le gestionnaire de
tâches : au-delà de 6 Go, c'est ce symptôme.

### Le rapprochement renvoie « service indisponible »

`worker-ai` démarre, ou les modèles sont absents.

```bash
docker compose logs worker-ai --tail 30
docker compose exec worker-ai python -c "from app.services.embeddings import get_embedder; print(get_embedder().dimensions)"
```

Doit afficher `384`.

`worker-ai` tourne délibérément à **concurrence 1**. Celery fonctionne par
préfork : chaque processus charge sa propre copie du modèle de 470 Mo. Routé
vers une file servie à concurrence 8, il a mis 3,7 Go de poids identiques en
mémoire et emporté la machine hôte. Ne pas remonter ce nombre en croyant
accélérer les choses.

### Une source ne remonte rien

L'écran **Sources & santé** dit pourquoi : identifiants manquants, session
expirée, ou aucun résultat. Un run vide qui ne s'explique pas est un bug ; un
run vide qui s'explique est une information.

---

## Arrêter proprement

```bash
docker compose stop
```

Puis, pour libérer la RAM que WSL2 conserve : quitter Docker Desktop depuis la
zone de notification, **puis** `wsl --shutdown`. L'ordre compte — sinon Docker
relance la machine virtuelle aussitôt.

> ⚠️ **`docker compose down -v` détruit les données.** Le `-v` supprime les
> volumes, donc tous les appels d'offres collectés, les CV importés et l'index
> vectoriel. `stop` suffit : les conteneurs redémarrent sur les mêmes volumes.

---

## Documentation

**Livrables du challenge**

| Document | Contenu |
|---|---|
| [`rapport-technique.md`](backend/docs/rapport-technique.md) | Architecture, stratégies LLM et RAG, résultats, méthode |
| [`benchmark-rag.md`](backend/docs/benchmark-rag.md) | Protocole d'évaluation, gold set, ablation, limites assumées |
| [`resultats-tests.md`](backend/docs/resultats-tests.md) | 750 tests, par module — XML JUnit à côté |
| [`api.md`](backend/docs/api.md) | Tous les chemins, généré depuis le schéma vivant |
| [`module-3-generation-documentaire.md`](backend/docs/module-3-generation-documentaire.md) | La génération documentaire en détail |
| [`recette.md`](backend/docs/recette.md) | Protocole de recette, écran par écran |

**Documentation technique**

| Document | Contenu |
|---|---|
| [`backend/README.md`](backend/README.md) | Architecture détaillée, choix de conception, structure |
| [`architecture.md`](backend/docs/architecture.md) | Les composants et leurs échanges |
| [`configuration.md`](backend/docs/configuration.md) | Chaque réglage, et ce qu'il change |
| [`setup.md`](backend/docs/setup.md) | Installation hors Docker |
| [`deployment.md`](backend/docs/deployment.md) | Mise en production |
| [`developer-guide.md`](backend/docs/developer-guide.md) | Ajouter un connecteur, un gabarit, une règle |
| [`parcours-olivebid.html`](parcours-olivebid.html) | Le parcours de bout en bout, à ouvrir dans un navigateur |

Et <http://localhost:8000/docs> — l'API, testable directement depuis le
navigateur.

Le code lui-même porte ses raisons : les décisions non évidentes sont
expliquées en commentaire à l'endroit où elles s'appliquent, avec la mesure qui
les a motivées.
