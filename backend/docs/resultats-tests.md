# Résultats de la suite de tests

Exécution reproductible :

```bash
docker compose run --rm --no-deps worker-ai \
    python -m pytest tests -q --junit-xml=resultats.xml
```

Le XML JUnit brut est à côté de ce fichier : [`resultats-tests.xml`](resultats-tests.xml).

---

## Synthèse

| | |
|---|---|
| Tests exécutés | **750** |
| Échecs | **0** |
| Erreurs | **0** |
| Ignorés | 0 |
| Durée | 20.4 s |

**Deux modules sont exclus de cette exécution** et c'est volontaire :
`test_api.py` et `test_http_client.py` dépendent de `respx`, une dépendance
de développement absente des images d'exécution. Les lancer ici reviendrait
à installer dans l'image de production un paquet qui n'y a pas sa place ;
ils tournent dans un checkout de développement.

La suite s'exécute dans un conteneur jetable plutôt que dans celui de
l'API. Lancée dans l'API, elle l'avait fait tuer par l'OOM killer : 768 Mo
de limite ne suffisent pas pour le serveur **et** la suite, et cette limite
est précisément ce qui protège la machine hôte.

---

## Par module

| Module | Tests |
|---|---|
| `test_j360` | 66 |
| `test_connectors` | 57 |
| `test_workers` | 53 |
| `test_pipeline` | 46 |
| `test_core` | 41 |
| `test_parsing` | 35 |
| `test_scoring` | 35 |
| `test_cv_structure` | 30 |
| `test_capture` | 28 |
| `test_curl_import` | 28 |
| `test_redaction` | 28 |
| `test_validation` | 27 |
| `test_adaptation` | 26 |
| `test_llm` | 22 |
| `test_profile_search` | 22 |
| `test_matching` | 20 |
| `test_chunking` | 19 |
| `test_extraction` | 19 |
| `test_shortlist` | 19 |
| `test_deduplication` | 16 |
| `test_document_qa` | 16 |
| `test_cover_letter` | 15 |
| `test_templates` | 15 |
| `test_compliance` | 14 |
| `test_generation` | 13 |
| `test_memory` | 11 |
| `test_vectors` | 11 |
| `test_documents` | 9 |
| `test_embeddings` | 9 |

---

## Ce que les plus denses vérifient

| Module | Objet |
|---|---|
| `test_connectors` (57) | Registre, préconditions, tolérance aux pannes |
| `test_scoring` (35) | Pondération, explicabilité, pièges d'homonymes |
| `test_cv_structure` (30) | Ancrage sur les plages de dates, forme des intitulés, formes féminines |
| `test_redaction` (28) | Caviardage avant tout envoi à un tiers |
| `test_adaptation` (26) | Garde-fous anti-invention : technologies, acronymes, années, appui sémantique |
| `test_llm` (22) | Verrou de périmètre, bornes, ce qui part sur le réseau |
| `test_extraction` (19) | PDF numérique, bascule OCR, HTML |
| `test_shortlist` (19) | Capture figée, décisions humaines, verrou de validation, sélection vide |
| `test_document_qa` (16) | Quatre contrôles sur le document rendu, terminaison de la boucle de reprise |
| `test_cover_letter` (15) | Périmètre de ce que la lettre peut affirmer, refus entier, repli |
| `test_templates` (15) | Bac à sable Jinja, catalogue de variables, refus au dépôt |
| `test_compliance` (14) | Couverture, preuves par ligne, exclusion du dénominateur |
| `test_generation` (13) | Refus, filigrane, provenance du document |
| `test_memory` (11) | Référentiel : entrée, rappel, état vide |
| `test_vectors` (11) | Index : écriture, recherche, suppression par propriétaire |

