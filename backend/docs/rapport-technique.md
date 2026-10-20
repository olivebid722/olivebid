# OliveSoft — Rapport technique

Système d'intelligence RFP et de génération de propositions commerciales.

Challenge CSTAM 3.0 × OliveSoft — *Automated RFP Intelligence & Commercial
Proposal Generation System*.

---

## 1. Ce que fait la plateforme

Un acheteur publie une consultation. Entre cette publication et une
proposition commerciale remise, une équipe commerciale fait aujourd'hui, à la
main : surveiller les portails, lire le cahier des charges, se renseigner sur
l'acheteur, retrouver les missions comparables déjà livrées, choisir les
consultants, et rédiger le dossier.

OliveBid automatise la chaîne et **place un humain devant chaque document qui
sort**.

```
   détection          enrichissement        rapprochement       production
  ┌──────────┐       ┌──────────────┐      ┌─────────────┐    ┌───────────┐
  │ portails │──────▶│ agent        │─────▶│ matching    │───▶│ deck      │
  │ feeds    │       │ prospect     │      │ CV ↔ besoin │    │ CV, lettre│
  │ imports  │       │ (web, agent) │      │ références  │    │ matrice   │
  └──────────┘       └──────────────┘      └─────────────┘    └───────────┘
       │                     │                     │                 │
       ▼                     ▼                     ▼                 ▼
   tender_passages    prospect_dossiers     cv_passages      past_responses
                                          project_references
                                     ╰──────── Qdrant ────────╯
                         ▲
                 verrou humain ──────────────────────────────┘
                 (sélection validée, document approuvé)
```

### 1.1 Volumétrie

| | |
|---|---|
| Backend applicatif | 35 504 lignes Python |
| Tests | 10 947 lignes, **750 tests** |
| Frontend | 8 182 lignes TypeScript / React |
| Configuration déclarative | 1 603 lignes YAML |
| Services métier · routers · modèles | 37 · 21 · 15 |
| Migrations · tâches Celery · écrans | 19 · 13 · 14 |

---

## 2. Architecture

### 2.1 Les services et leur profil de ressources

Le découpage des workers n'est pas cosmétique : chaque service regroupe les
tâches qui partagent un **profil de ressources**, et porte une limite mémoire.

| Service | Rôle | Limite |
|---|---|---|
| `api` | FastAPI, async, aucun modèle chargé | 768 Mo |
| `worker-scraping` | Réseau lent, Playwright | 1,5 Go |
| `worker-pipeline` | CPU : extraction, OCR, scoring | 1 Go |
| `worker-ai` | **Mémoire** : encodeur 470 Mo, agent, rappels | 2 Go |
| `worker-support` | Notifications, maintenance | 512 Mo |
| `beat` | Planification | 256 Mo |

**C'est l'absence de ces limites qui avait fait tomber la machine hôte.** Un
worker qui gonfle emporte désormais un seul conteneur ; `task_reject_on_worker_lost`
remet sa tâche en file et `restart: unless-stopped` le relance. L'incident
devient une tâche rejouée.

`worker-ai` tourne délibérément à **concurrence 1** : Celery fonctionne par
préfork, chaque processus charge sa propre copie du modèle, et à concurrence 8
cela faisait 3,7 Go de poids identiques en mémoire.

### 2.2 Une règle architecturale, mesurée

> **L'encodeur ne vit que sur `worker-ai`.**

Une première version du rappel de références l'appelait directement depuis le
handler HTTP. Mesuré : l'API passait à **765,8 Mio sur une limite de 768** —
trois mégaoctets de l'OOM killer. Après bascule vers le worker : **91,7 Mio**.

Un endpoint qui charge discrètement le modèle ailleurs ne dépense pas
seulement de la mémoire : il rend caduques les limites de tous les autres
services.

### 2.3 Persistance

| Magasin | Contenu |
|---|---|
| PostgreSQL | 15 tables — avis, CV, sélections, documents, références, dossiers prospect, clés |
| Qdrant | 4 collections de passages vectorisés |
| MinIO | Fichiers sources, gabarits, documents produits, archives |
| Redis | Courtier Celery, résultats, limitation de débit |

**Toutes les clés étrangères sont `SET NULL`, jamais `CASCADE`** (sauf
sélection → candidats). Un avis purgé par rétention ou un CV supprimé à la
demande d'un candidat ne doit pas effacer la trace qu'une décision humaine a
été prise.

---

## 3. Stratégie RAG

### 3.1 Quatre collections, pas une avec un champ `type`

| Collection | Contenu | Pourquoi séparée |
|---|---|---|
| `tender_passages` | Avis et cahiers des charges | Documents publics, volumétrie élevée |
| `cv_passages` | CV des consultants | **Données personnelles** — ne doivent jamais remonter dans une recherche d'avis |
| `project_references` | Projets livrés | Ce que l'entreprise a **fait** — utilisable comme preuve |
| `past_responses` | Propositions approuvées | Ce que l'entreprise a **écrit** — utilisable comme style |

Les deux dernières sont la distinction qui compte : les confondre laisserait
une tournure de phrase être citée comme expérience.

### 3.2 Le modèle, choisi par mesure

`paraphrase-multilingual-MiniLM-L12-v2`, 384 dimensions, ONNX sur CPU.

Comparé à `all-MiniLM-L6-v2` sur le même corpus :

| | paires non liées | paires positives |
|---|---|---|
| `all-MiniLM-L6-v2` | 0,166 | 0,489 |
| **`paraphrase-multilingual`** | **0,042** | 0,494 |

Les positives sont équivalentes. Ce que le multilingue apporte, c'est la
capacité de dire « ces deux textes n'ont rien à voir » — condition pour qu'un
seuil veuille dire quelque chose.

### 3.3 Granularité du découpage

Un CV entier dans un seul vecteur moyenne l'en-tête, les compétences, deux
missions, un diplôme et les langues. Mesuré par `scripts/benchmark_rag.py` :

| Découpage | P@1 | nDCG@5 | R@5 | Faux positifs |
|---|---|---|---|---|
| 1 200 car. *(défaut d'origine)* | 0,571 | 0,662 | 0,714 | 1 |
| 700 car. | 1,000 | 0,747 | 0,714 | 1 |
| 380 car. | 0,857 | 0,795 | 0,810 | 2 |
| **250 car.** *(retenu)* | **1,000** | **0,873** | **0,881** | 1 |

250 est meilleur ou à égalité sur chaque métrique. Détail, limites et
protocole : [`benchmark-rag.md`](benchmark-rag.md).

### 3.4 Les seuils, et pourquoi ils diffèrent

| Usage | Plancher | Raison |
|---|---|---|
| Rappel de style (`past_responses`) | 0,35 | Une formulation vaguement pertinente se lit encore |
| Rappel de références (`project_references`) | **0,45** | Une **expérience** vaguement pertinente est une fausse affirmation |
| Domaine métier (`field_of_work`) | 0,15 | En deçà, non-correspondance |

---

## 4. Stratégie LLM

### 4.1 Où un modèle intervient, et où il n'intervient pas

| Étape | Modèle ? |
|---|---|
| Nettoyage d'OCR abîmé | oui |
| Lecture structurée des exigences d'un CCTP | oui |
| Reformulation des missions d'un CV | oui, optionnelle |
| Rédaction de la lettre | oui |
| **Recherche prospect (agent)** | **oui — seul usage sans repli** |
| Édition d'une slide par prompt | oui |
| Extraction de la chronologie d'un CV | **non** — expressions régulières |
| Remplissage d'un gabarit | **non** — déterministe |
| **Matrice de conformité** | **non — zéro appel** |
| Scoring de pertinence | **non** — catalogue et poids |

La matrice est délibérément sans modèle : **un document dont le rôle est de
dire ce qui manque ne doit pas être rédigé par quelque chose qui sait combler
un trou par une phrase.**

### 4.2 Le modèle est une amélioration, jamais une dépendance

Sans clé, chaque étape retombe sur son résultat déterministe et la plateforme
fonctionne. Une clé absente, un quota épuisé ou une panne coûtent de la
qualité, jamais de la disponibilité. Cette propriété a été exercée en vrai :
pendant une partie du développement le quota du fournisseur était épuisé, et
la chaîne complète continuait de produire des documents.

Seul l'agent y échappe, et c'est structurel : un agent choisit ses actions, il
n'existe pas de version déterministe de « va chercher qui est cet acheteur ».

### 4.3 Les garde-fous anti-invention

Quatre mécanismes, appliqués à toute reformulation :

| Garde-fou | Mécanisme | Effet |
|---|---|---|
| Technologies | Lexique de 87 entrées, correspondance **mot entier** | Rejet |
| Acronymes | Tout sigle majuscule absent de la source | Rejet |
| Années | Toute année absente de la source | Rejet |
| Appui sémantique | Similarité par phrase contre le meilleur appui | `< 0,22` rejet · `0,22–0,45` signalement |

Les trois premiers sont **déterministes et invariants à la langue** —
indispensable ici, puisque le corpus est anglophone et la sortie francophone :
toute comparaison lexicale de prose ordinaire est défaite par la traduction.

Calibrage du quatrième, sur paires réelles :

| Cas | Appui par phrase |
|---|---|
| Invention | 0,176 |
| Hors sujet | 0,193 |
| Compression fidèle | 0,257 |
| Reformulation fidèle | 0,418 |

L'écart de 0,064 entre une invention et une compression fidèle n'autorise pas
un seuil de fidélité. Le contrôle est donc scindé : plancher d'absurdité à
0,22, signalement entre 0,22 et 0,45.

Vérifié sur le chemin d'édition par prompt :

```
reformulation fidèle     ACCEPTÉ
invente une techno       REFUSÉ    Kafka, Snowflake
invente un acronyme      REFUSÉ    HDS, RGAA
invente une année        REFUSÉ    invented_year
triple la longueur       REFUSÉ    too_long
```

### 4.4 Souveraineté

| Verrou | Mise en œuvre |
|---|---|
| **Portée** | `tenders` \| `tenders_and_cvs` \| `off`, vérifié à chaque appel, échec fermé sur un type inconnu |
| **Caviardage** | Noms, e-mails, téléphones retirés **avant** l'envoi — 28 tests |
| **Plafond** | 12 000 caractères en entrée, jetons bornés en sortie |
| **Traçabilité** | `tokens_in`, `tokens_out`, `model` lus de la réponse et journalisés |

Un avis est un document public ; un CV est une donnée personnelle. `scope`
sépare les deux et vaut `tenders` par défaut — le côté sûr.

### 4.5 Clés apportées par l'utilisateur

Une organisation dépose ses propres clés OpenAI, Anthropic, Mistral,
OpenRouter, Ollama, Tavily ou Brave depuis l'interface. Chiffrées au repos
(Fernet), testées au dépôt, jamais réaffichées — seuls les quatre derniers
caractères restent visibles.

**Sans clé de chiffrement configurée, la plateforme refuse d'enregistrer** et
dit pourquoi. Générer une clé en douce ferait afficher « enregistrée » au-dessus
d'une colonne lisible par quiconque récupère un dump : pire que refuser,
parce que c'est cru.

Ordre de résolution : clé de l'organisation → variable d'environnement →
rien, et le chemin déterministe prend le relais.

---

## 5. L'agent de recherche prospect

### 5.1 Une boucle, pas un prompt

Tout autre usage du modèle ici est un aller-retour : on formule entièrement la
question, on analyse une réponse. C'est un **appel**. En enchaîner plusieurs en
dur, c'est une *chaîne*. Ni l'un ni l'autre n'est un agent, et la différence
n'est pas de vocabulaire : dans une chaîne **nous** décidons de la suite, ici
c'est le modèle.

Trace réelle, sur un acheteur public :

```
recherche_web    Bouygues Telecom secteur activité             2087 car.
ouvrir_page      fr.wikipedia.org/wiki/Bouygues_Telecom        6000 car.
recherche_web    Bouygues Telecom entrepôt de données projet   2232 car.
recherche_web    "entrepôt de données" Bouygues Telecom        2334 car.
ouvrir_page      corporate.bouyguestelecom.fr/.../data         5217 car.
recherche_web    Bouygues Telecom Snowflake entrepôt           2134 car.
recherche_web    Bouygues Telecom Tableau décisionnel          2207 car.
ouvrir_page      bouygues.com/bouygues-telecom                   36 car. ÉCHEC
```

Le modèle **a reformulé ses propres requêtes** quand les premières ne
répondaient pas — guillemets, puis nom de produit. Personne ne le lui a dit.

Résultat : sept catégories de faits, **toutes sourcées**, trois pages
confirmant l'entité. Un outil a échoué sans faire tomber le dossier.

### 5.2 Deux protocoles d'outil

Le protocole `tools` d'OpenAI quand le fournisseur l'implémente ; sinon un
repli où les outils sont décrits dans le prompt et le modèle répond par une
action JSON. Le dossier enregistre lequel a servi — un résultat obtenu par le
repli n'est pas une preuve que l'appel d'outil natif fonctionne.

### 5.3 Le garde-fou d'entité

Interrogé sur une entreprise **fictive**, l'agent a cherché sept fois, n'a rien
trouvé, puis s'est rabattu sur un vrai cabinet au nom proche et a rapporté
*ses* faits comme ceux du prospect. Chaque fait portait une URL : la règle de
source tenait parfaitement. **La source parlait de quelqu'un d'autre.**

Le correctif est déterministe : une page ne confirme l'acheteur que si son nom
distinctif y figure comme **expression contiguë**. Le recouvrement de mots ne
suffisait pas — la page contenait « Lumen », pas « lumen mode ». Sans
confirmation, les faits sont **jetés** et le dossier sort en
`entity_not_found`.

| Acheteur | Entité confirmée | Faits |
|---|---|---|
| Bouygues Telecom | ✅ 3 pages | 7 / 7 |
| Tunisie Telecom | ✅ 3 pages | 7 / 7 |
| *Entité fictive* | ❌ | **0 — refusé** |

### 5.4 Bornes

`max_iterations` borne la conversation, `max_tokens_total` la dépense, et le
dossier dit lequel a été atteint. Un run interrompu est un dossier **partiel
marqué partiel**, jamais un dossier qui a l'air fini. Les 429 déclenchent un
backoff (2 s, 5 s, 12 s) puis un échec propre.

---

## 6. Génération documentaire

### 6.1 Les gabarits sont des données

Un gabarit est un fichier déposé, pas du code. Ajouter le format d'un client
est un **upload**, pas une livraison. Les variables sont découvertes à la
lecture du fichier et confrontées au catalogue : un gabarit qui demande une
variable inconnue est refusé **à la porte**, pendant que son auteur le tient
encore — pas au moment de la génération, trois semaines plus tard, devant une
échéance.

| Type | Format | Variables |
|---|---|---|
| CV adapté | `.docx` | 19 |
| Fiche consultant | `.docx` | 19 |
| Matrice de conformité | `.docx` | 13 |
| Lettre | `.docx` | 10 |
| **Proposition commerciale** | **`.pptx`** | **39** |

### 6.2 Deux moteurs, deux raisons

Le `.docx` passe par `docxtpl`, qui injecte Jinja dans le XML — un gabarit
Word est donc du **code exécutable**, et le rendu se fait en
`SandboxedEnvironment`.

Le `.pptx` n'a pas de moteur de template : on substitue `{{ nom }}` et rien
d'autre. Un gabarit incapable d'exprimer une boucle est incapable d'exprimer
`__class__` — le bac à sable que le chemin Word exige n'a ici rien à garder.

Deux conséquences techniques documentées : les *runs* PowerPoint sont recollés
avant substitution (PowerPoint découpe `{{ mission_titre }}` en trois
morceaux), et les blocs de référence sont **indexés plutôt que bouclés**,
python-pptx n'offrant aucun moyen stable de dupliquer une diapositive.

### 6.3 Le PDF est rendu, pas converti

Convertir le `.pptx` demandait LibreOffice headless — 400 Mo. Le PDF est rendu
depuis **le même dictionnaire de contexte**, par un second moteur de 200 ko.
Les deux disent donc la même chose par construction, et non par une étape de
conversion qui peut dériver. Les deux fichiers sont écrits à la génération :
reconstruire le contexte au téléchargement relancerait le rappel de
références, et un PDF récupéré plus tard pourrait citer d'autres projets que
les slides qu'il prétend refléter.

### 6.4 Validation humaine

| Action | Effet |
|---|---|
| Approuver | Statut `approved`, approbateur et date enregistrés, **document re-rendu sans filigrane**, texte versé au référentiel |
| Refuser | Statut `superseded`, motif conservé |

Le filigrane est **rendu dans le fichier**, pas attaché à la ligne : il figure
sur les sept diapositives, parce que quelqu'un imprime la page 4 et la fait
circuler. L'approbation re-rend donc le document — **sans le modèle**, même
s'il avait été adapté : relancer le LLM produirait une formulation différente
de celle qu'un humain vient de signer.

### 6.5 Édition par prompt

Quatre champs de prose sont modifiables : titre, lecture du besoin, approche,
résumé d'équipe. Ne le sont pas : les références citées, leurs résultats, les
noms des consultants, le taux de couverture.

> Une équipe commerciale peut reformuler son **argument**. Elle ne peut pas
> reformuler sa **preuve**.

Les refus sont **enregistrés**, pas avalés : c'est la trace qui rend un
« human-in-the-loop » relisible plutôt que simplement interactif.

---

## 7. Scoring et matching

### 7.1 Pertinence d'une consultation

Agrégation pondérée de critères indépendants, chacun normalisé et
**accompagné d'une explication lisible**. Rien n'est codé en dur : ajouter un
critère est une entrée dans `scoring.yaml`.

| Critère | Poids |
|---|---|
| Domaine métier | 0,38 |
| Proximité de l'échéance | 0,22 |
| Mots-clés | 0,13 |
| Localisation | 0,13 |
| Budget | 0,09 |
| Organisation | 0,05 |

Les cinq lignes de service d'OliveSoft portent chacune **deux vocabulaires** :
`terms` pour scorer (ce que l'entreprise appelle son offre — Snowflake,
Power BI) et `search_terms` pour interroger les portails (ce qu'un acheteur
écrit — « informatique décisionnelle »). Chercher « Snowflake » sur un portail
ne renvoie rien ; scorer sur « données » ne sépare rien.

**Le piège des homonymes.** Le profil précédent contenait `SAGE`, qui désigne
aussi un Schéma d'Aménagement et de Gestion des Eaux : le jeton nu classait un
marché de sondages pédologiques à 0,81, devant tous les vrais avis
informatiques. Le catalogue actuel évite `Tableau` nu pour la même raison et
ne garde que `Tableau Software`. Deux tests gardent la règle.

### 7.2 Résultats

| Consultation | Profils classés |
|---|---|
| Unification de la donnée client | Karim Bouaziz **0,80** · Mélanie Ferrand 0,78 |
| Reporting décisionnel | Camille Rouvier **0,85** · Sarra Jendoubi 0,80 |
| Salesforce Service Cloud | Nadia Chaabane **0,90** · Mélanie Ferrand 0,83 |
| **Réfection de toiture** | **aucun** |

### 7.3 Matrice de conformité

```
taux = couvertes / (couvertes + non_couvertes)
```

Les exigences non évaluables depuis un CV — méthode, prix, engagement de
présence — sont **exclues du dénominateur** et comptées séparément. Sans cette
exclusion, un dossier afficherait « 92 % de couverture » en ayant sauté
« décrire la méthode envisagée ».

---

## 8. Robustesse

### 8.1 Cas dégradés traités

| Entrée | Comportement |
|---|---|
| Spécification incomplète | Lignes `à traiter`, champs vides listés, refus motivés |
| Données web bruitées | Garde-fous anti-invention, confirmation d'entité, outil en échec rapporté au modèle comme texte |
| Référence interne absente | Blocs supprimés du deck plutôt que cadres vides |
| Modèle indisponible | Repli déterministe partout sauf l'agent |
| Portail figé | Disjoncteur par source, les autres continuent |
| Quota atteint | Backoff puis échec propre, état partiel conservé |
| Clé mal saisie | Testée au dépôt, 429 distingué de 401 |

### 8.2 Tests

**750 tests**, 10 947 lignes. Répartition des plus denses :

| Module | Tests |
|---|---|
| Structure de CV | 30 |
| Adaptation et anti-invention | 26 |
| Sélection figée | 19 |
| Contrôle qualité documentaire | 16 |
| Gabarits · lettre | 15 · 15 |
| Conformité | 14 |
| Génération | 13 |

### 8.3 Deux fragilités trouvées dans les tests eux-mêmes

Un test d'extraction construisait un PDF de **107 caractères** pour un seuil de
bascule OCR à **120** : il passait là où Tesseract est absent et échouait
partout où il est installé. Il mesurait la frontière de l'OCR en prétendant
mesurer l'extraction numérique.

Un test du verrou LLM supposait « pas de clé d'environnement = modèle
désactivé ». Depuis que les clés peuvent être apportées, il dépendait du
contenu d'une base — ce qu'un test de la règle de périmètre ne doit jamais
faire.

---

## 9. Méthode

Une discipline a gouverné le développement : **lire le document produit, pas
les compteurs.**

Presque chaque défaut sérieux a été trouvé en ouvrant un fichier généré, pas
en regardant un test vert :

| Vu en lisant | Cause |
|---|---|
| « CV Karim Bouaziz Consultant gouvernance et qualité des » imprimé comme un nom | Un libellé de liste utilisé comme identité ; le détecteur de nom exige un en-tête d'entreprise, règle mesurée sur 344 CV |
| « La mission relève de Data Platform, AI Development… » | La phrase déduisait la nature de la mission des **références rappelées** — une référence faible faisait affirmer une ligne de service |
| Même citation sous quatre technologies différentes | Les passages probants étaient pris par score, sans exiger la technologie de la ligne |
| Fragments de mission imprimés comme intitulés de poste | Règle positionnelle sans contrôle de forme |

Et la mesure avant l'intuition : le découpage à 250 caractères a été adopté
**contre** mon choix initial de 380, parce que le benchmark a tranché.

---

## 10. Pour aller plus loin

| Document | Contenu |
|---|---|
| [`benchmark-rag.md`](benchmark-rag.md) | Protocole, gold set, ablation, limites |
| [`module-3-generation-documentaire.md`](module-3-generation-documentaire.md) | Génération documentaire en détail |
| [`architecture.md`](architecture.md) | Diagrammes de la chaîne d'ingestion |
| [`api.md`](api.md) | Surface HTTP |
| [`configuration.md`](configuration.md) | Réglages et leurs justifications |
