# Évaluation de la recherche sémantique

Mesure du rappel de profils : étant donné une consultation, le système
remonte-t-il les consultants qu'il aurait fallu proposer ?

Reproductible par :

```bash
docker compose exec -T worker-ai python scripts/benchmark_rag.py
docker compose exec -T worker-ai python scripts/benchmark_rag.py --ablation
```

---

## 1. Protocole

### 1.1 Ce qui est mesuré

Pour chaque consultation, le système classe les CV par similarité. Un CV est
**pertinent** si le jeu de référence le déclare tel.

| Métrique | Question à laquelle elle répond |
|---|---|
| **P@k** | Sur les *k* profils remontés, combien auraient dû l'être |
| **R@k** | Sur les profils qui auraient dû remonter, combien l'ont fait |
| **MRR** | Moyenne de 1/rang du premier profil pertinent — combien un lecteur descend |
| **nDCG@k** | Comme P@k, mais un profil pertinent au rang 1 compte plus qu'au rang 5 |
| **Faux positifs** | Profils franchissant le seuil sur une consultation **hors périmètre** |

Le classement d'un CV est le score de **son meilleur passage**, ce qui est la
façon dont le moteur de rapprochement le lit.

### 1.2 Le corpus

| | |
|---|---|
| Profils | 14 — 12 consultants sur les cinq lignes de service, 2 hors périmètre |
| Consultations | 10 — 7 dans le métier, 3 hors métier |
| Modèle | `paraphrase-multilingual-MiniLM-L12-v2`, 384 dimensions, ONNX CPU |
| Seuil de faux positif | 0,45 |

### 1.3 Le jeu de référence

Il est construit à partir de la **conception du corpus** : chaque CV a été écrit
pour une ligne de service, chaque consultation en vise une, et un couple est
pertinent lorsque les lignes se rencontrent. Il est inscrit en clair dans
`scripts/benchmark_rag.py`, indexé par **nom de fichier** — les noms affichés
sont dérivés, et les indexer dessus lierait le jeu de référence à l'extracteur
d'identité qu'il contribue à mesurer.

**Les trois consultations hors périmètre portent un ensemble pertinent vide,
délibérément.** Elles ne sont notées qu'en précision : tout ce qui franchit le
seuil est un faux positif. Un système qui ne refuse jamais n'est pas un système
qui discrimine, et un corpus où tout correspond ne prouve rien — le classement
paraît parfait parce qu'on ne lui a jamais demandé de refuser quoi que ce soit.

### 1.4 Ce que ce jeu de référence ne prouve pas

La même intention a produit le corpus **et** les étiquettes. Cela le rend
honnête pour **comparer deux configurations du même système** — les étiquettes
ne bougent pas d'une exécution à l'autre — et faible comme **verdict absolu**.
Un chiffre absolu demanderait des consultations et des CV que l'auteur du
moteur n'a jamais vus. Ce corpus n'existe pas ici, et le dire coûte moins cher
que de laisser croire le contraire.

---

## 2. Résultats

Configuration retenue : passages de **250 caractères**, recouvrement 40.

| | P@1 | P@3 | P@5 | R@1 | R@3 | R@5 | nDCG@1 | nDCG@3 | nDCG@5 | MRR |
|---|---|---|---|---|---|---|---|---|---|---|
| **250 car.** | **1,000** | 0,619 | 0,400 | 0,452 | 0,810 | 0,881 | **1,000** | 0,836 | 0,873 | **1,000** |

Faux positifs sur les 3 consultations hors métier : **1**.

Détail du rang du premier profil pertinent :

| Consultation | Objet | Rang |
|---|---|---|
| CONS-2026-031 | Entrepôt de données et gouvernance | **1** |
| CONS-2026-034 | Reporting décisionnel | **1** |
| CONS-2026-038 | Intégration SIRH / paie | **1** |
| CONS-2026-041 | Prévision de la demande | **1** |
| CONS-2026-044 | Salesforce Service Cloud | **1** |
| CONS-2026-047 | Plateforme de données clients | **1** |
| CONS-2026-052 | Agent conversationnel | **1** |

**Lecture.** P@1 et MRR à 1,000 signifient qu'un profil pertinent arrive en tête
sur les sept consultations. P@5 à 0,400 n'est pas une contre-performance : il y
a deux ou trois profils pertinents par consultation, donc cinq résultats
contiennent nécessairement des non-pertinents — c'est R@5 à 0,881 qui dit que
l'essentiel des bons profils a été retrouvé.

---

## 3. Ablation : la taille des passages

Tout est re-découpé et ré-encodé **en mémoire** à chaque configuration, donc
une exécution compare des *fonctions de rappel* et non l'état de l'index. Aucun
effet d'ordre, aucune ré-indexation, résultats reproductibles depuis la base.

| Découpage | P@1 | P@3 | R@5 | nDCG@5 | MRR | Faux positifs |
|---|---|---|---|---|---|---|
| **1 200 car.** *(défaut d'origine)* | 0,571 | 0,476 | 0,714 | 0,662 | 0,786 | 1 |
| 700 car. | 1,000 | 0,476 | 0,714 | 0,747 | 1,000 | 1 |
| 380 car. | 0,857 | 0,571 | 0,810 | 0,795 | 0,929 | 2 |
| **250 car.** *(retenu)* | **1,000** | **0,619** | **0,881** | **0,873** | **1,000** | 1 |

### 3.1 Pourquoi le découpage change quelque chose

Un CV du corpus fait 834 à 1 041 caractères, soit 181 à 248 tokens — **sous la
limite de 256 de l'encodeur**. Rien n'est tronqué : l'hypothèse d'une troncature
a été testée et écartée. Le problème est la **granularité**. Un vecteur unique
pour un CV entier moyenne l'en-tête, la liste de compétences, deux missions, un
diplôme et les langues ; ce que l'acheteur demandait précisément se dissout
dans la moyenne.

Mesuré sur une consultation « plateforme de données clients », en découpant :

| | 1 bloc | découpé | écart |
|---|---|---|---|
| Mélanie Ferrand | 0,483 | 0,593 | +0,110 |
| Léa Fontanier | 0,396 | 0,592 | +0,196 |
| Karim Bouaziz | 0,481 | 0,573 | +0,092 |
| **Brigitte Lemoine** *(comptable)* | 0,259 | 0,370 | +0,111 |
| **Olivier Tancrède** *(génie civil)* | 0,190 | **0,172** | **−0,018** |

Les profils pertinents gagnent ; le leurre le plus éloigné perd. L'écart entre
le meilleur profil et l'ingénieur génie civil passe de **0,29 à 0,42**.

### 3.2 Ce que l'ablation ne dit pas

**Le jeu de référence note sept consultations**, donc chacune déplace P@1 de
0,143. L'écart entre 250, 380 et 700 vaut une ou deux consultations : il n'est
**pas significatif** pris isolément. Ce qui est robuste, parce que vrai sur
toutes les métriques à la fois, c'est que **1 200 est le pire** et que réduire
améliore.

250 a été retenu parce qu'il est **meilleur ou à égalité sur chaque métrique**,
faux positifs compris : il n'y avait aucun arbitrage à rendre. 380 avait été
choisi par intuition avant que le benchmark n'existe ; le benchmark a tranché
contre.

**Ces CV font environ 1 000 caractères.** Un vrai CV de trois pages produirait
beaucoup plus de passages à cette taille, ce que ce corpus ne permet pas de
tester. Le benchmark est à rejouer sur des CV réels avant de transporter le
chiffre ailleurs.

**Les appels d'offres conservent 1 200 caractères.** Le même raisonnement vaut
probablement, mais il n'a pas été mesuré — et un nombre repris par intuition
est la façon dont un seuil réglé devient du folklore.

---

## 4. Journal des décisions

| Décision | Fondement |
|---|---|
| Passages CV à 250 caractères | Ablation § 3 — meilleur ou égal sur toutes les métriques |
| Appels d'offres à 1 200 | Non mesuré ; inchangé plutôt que supposé |
| `paraphrase-multilingual-MiniLM` plutôt que `all-MiniLM` | Paires non liées notées 0,042 contre 0,166 ; paires positives équivalentes (0,494 / 0,489). Le multilingue sait dire « ces deux textes n'ont rien à voir », ce qui est la condition pour qu'un seuil veuille dire quelque chose |
| Seuil de rappel des références à 0,45 | Plus haut que les 0,35 du référentiel de style : une formulation vaguement pertinente se lit encore, une **expérience** vaguement pertinente est une fausse affirmation |
| Consultations hors périmètre dans le jeu de référence | Un corpus où tout correspond ne mesure pas la discrimination |
