# Référence de l'API

**Généré depuis le schéma OpenAPI vivant**, pas tenu à la main — la version
précédente avait dérivé d'une vingtaine d'endpoints. Les commentaires qui
expliquent *pourquoi* une route se comporte ainsi sont écrits, eux : cette
partie ne se dérive pas.

Schéma interactif : <http://localhost:8000/docs>

| | |
|---|---|
| Chemins | **68** |
| Opérations | **80** |
| Groupes | 17 |

---

## Conventions

| | |
|---|---|
| Authentification | En-tête `X-API-Key` |
| Isolation | Chaque requête porte une organisation ; une ressource d'une autre répond **404**, jamais 403 — un 403 confirmerait qu'elle existe |
| Asynchrone | `202 Accepted` avec un identifiant de tâche quand le travail dépasse la seconde |
| Erreurs | `{code, message, request_id, retryable}` ; `request_id` se retrouve dans les journaux |

### Codes de refus les plus fréquents

| Code | Signification |
|---|---|
| `409` | Sélection non validée, ou document déjà approuvé |
| `422` | Aucun profil retenu, gabarit absent, variable inconnue, acheteur non nommé |
| `503` | Worker IA indisponible, ou clé de chiffrement non configurée |

---

## Santé

Sondes de vivacité et de disponibilité, par dépendance.

| Méthode | Chemin | Rôle |
|---|---|---|
| `GET` | `/health` | Detailed health |
| `GET` | `/health/live` | Liveness probe |
| `GET` | `/health/ready` | Readiness probe |
| `GET` | `/stats/journey` | The four phases, counted |

## Sources

État des connecteurs, disjoncteurs, raisons d'indisponibilité.

| Méthode | Chemin | Rôle |
|---|---|---|
| `GET` | `/sources` | List sources with health |
| `GET` | `/sources/registry` | Connector inventory as declared in configuration |
| `POST` | `/sources/sync` | Re-read connector configuration |
| `GET` | `/sources/{key}` | Get one source |
| `POST` | `/sources/{key}/reset-circuit` | Force the circuit breaker closed |
| `POST` | `/sources/{key}/toggle` | Enable or disable a source |

## Collectes

Lancement et suivi des collectes. Toujours asynchrone.

| Méthode | Chemin | Rôle |
|---|---|---|
| `POST` | `/scrape` | Launch a scraping job |
| `GET` | `/scrape/jobs` | List scraping jobs |
| `GET` | `/scrape/jobs/{job_id}` | Get a scraping job |
| `POST` | `/scrape/jobs/{job_id}/cancel` | Cancel a scraping job |

## Planifications

Collectes planifiées.

| Méthode | Chemin | Rôle |
|---|---|---|
| `GET` | `/schedules` | List schedules |
| `POST` | `/schedules` | Create a schedule |
| `GET` | `/schedules/presets` | Available interval presets |
| `DELETE` | `/schedules/{schedule_id}` | Delete a schedule |
| `GET` | `/schedules/{schedule_id}` | Get a schedule |
| `PUT` | `/schedules/{schedule_id}` | Update a schedule |
| `POST` | `/schedules/{schedule_id}/run` | Run a schedule now |
| `POST` | `/schedules/{schedule_id}/toggle` | Enable or disable a schedule |

## Import manuel

Dépôt manuel d'un avis.

| Méthode | Chemin | Rôle |
|---|---|---|
| `POST` | `/upload` | Upload a tender document |

## Appels d'offres

Les avis détectés, leur score et leurs pièces. `GET /tenders/{id}/candidates` lance un classement de profils sur le worker IA et attend le résultat.

| Méthode | Chemin | Rôle |
|---|---|---|
| `GET` | `/tenders` | List tenders |
| `GET` | `/tenders/stats/completeness` | What is missing from the corpus |
| `GET` | `/tenders/stats/overview` | Dashboard counters |
| `GET` | `/tenders/{tender_id}` | Get a tender |
| `GET` | `/tenders/{tender_id}/documents/{document_id}/download` | Get a time-limited download link for one attachment |
| `GET` | `/tenders/{tender_id}/download` | Get a time-limited download link for the original document |
| `GET` | `/tenders/{tender_id}/scores` | Scoring history |

## Recherche prospect

L'agent de recherche. `POST` crée la ligne en `pending` et met la tâche en file — un run prend vingt à soixante secondes, et tenir une connexion HTTP ouverte pendant ce temps est la façon dont une démonstration finit sur un timeout.

| Méthode | Chemin | Rôle |
|---|---|---|
| `GET` | `/tenders/{tender_id}/prospect` | The latest prospect dossier |
| `POST` | `/tenders/{tender_id}/prospect` | Launch prospect research on this tender's buyer |

## CV

Import et gestion des CV. La suppression retire aussi les passages de l'index vectoriel — un CV effacé qui reste consultable n'est pas effacé.

| Méthode | Chemin | Rôle |
|---|---|---|
| `GET` | `/cvs` | List imported CVs |
| `POST` | `/cvs` | Import a CV |
| `DELETE` | `/cvs/{cv_id}` | Remove an imported CV |
| `GET` | `/cvs/{cv_id}/download` | Get a time-limited link to the original CV |

## Recherche de profils

Recherche de profils sans avis : « qui avons-nous qui fait X ». Les technologies y sont toutes exigées, contrairement au matching sur avis où elles sont inférées d'un document.

| Méthode | Chemin | Rôle |
|---|---|---|
| `GET` | `/profiles/facets` | Criteria present in this organisation's CV base |
| `POST` | `/profiles/job-description` | Read a job description into search filters |
| `POST` | `/profiles/search` | Rank profiles against a query |

## Rapprochement de profils

Classement des CV contre un avis, puis gel de ce classement en sélection. Le classement est rejoué côté serveur plutôt que repris du navigateur : une capture est un enregistrement d'audit, et un enregistrement fourni par le client n'en est pas un.

| Méthode | Chemin | Rôle |
|---|---|---|
| `GET` | `/tenders/{tender_id}/candidates` | Rank CVs against this tender |
| `POST` | `/tenders/{tender_id}/shortlist` | Freeze the ranking into a shortlist a human can judge |

## Sélections figées

Une sélection figée. Les décisions sont individuelles et tracées ; la validation ne décide rien à la place de l'humain — un candidat laissé `pending` le reste, parce que « non retenu » n'est pas « refusé ».

| Méthode | Chemin | Rôle |
|---|---|---|
| `GET` | `/shortlists` | List frozen shortlists |
| `GET` | `/shortlists/{shortlist_id}` | Read one shortlist with its candidates |
| `PATCH` | `/shortlists/{shortlist_id}/entries/{entry_id}` | Retain or reject a candidate |
| `POST` | `/shortlists/{shortlist_id}/validate` | Lock the selection |

## Références projets

Les projets livrés — le troisième corpus, celui dont une proposition tire ses preuves. `GET /tenders/{id}/references` rappelle les missions comparables par similarité ; rien ne remonte sous le seuil.

| Méthode | Chemin | Rôle |
|---|---|---|
| `GET` | `/references` | List project references |
| `POST` | `/references` | Add a project reference |
| `DELETE` | `/references/{reference_id}` | Delete a reference |
| `GET` | `/references/{reference_id}` | Read one reference |
| `PATCH` | `/references/{reference_id}` | Update a reference |
| `GET` | `/tenders/{tender_id}/references` | Past projects comparable to this tender |

## Gabarits

La bibliothèque de gabarits. Un gabarit est un fichier déposé : ses variables sont découvertes à la lecture et confrontées au catalogue, et un gabarit qui en demande une inconnue est refusé **au dépôt**.

| Méthode | Chemin | Rôle |
|---|---|---|
| `GET` | `/templates` | List templates |
| `POST` | `/templates` | Upload a template |
| `GET` | `/templates/variables` | What a template of a given kind may ask for |
| `DELETE` | `/templates/{template_id}` | Retire a template version |
| `GET` | `/templates/{template_id}/download` | Signed link to the .docx |

## Documents produits

Production, téléchargement et édition par prompt. `?format=pdf` n'existe que pour une proposition commerciale : son PDF est rendu depuis le même contexte que les slides, pas converti.

| Méthode | Chemin | Rôle |
|---|---|---|
| `POST` | `/documents/{document_id}/approve` | Approve a document and remove its watermark |
| `GET` | `/documents/{document_id}/download` | Signed link to a document |
| `POST` | `/documents/{document_id}/refine` | Rewrite one slide's prose on instruction |
| `POST` | `/documents/{document_id}/reject` | Send a document back, with a reason |
| `GET` | `/shortlists/{shortlist_id}/audit` | Everything that produced this dossier |
| `GET` | `/shortlists/{shortlist_id}/documents` | Documents of one selection |
| `POST` | `/shortlists/{shortlist_id}/documents` | Produce one document per retained profile |
| `POST` | `/shortlists/{shortlist_id}/export` | Package the approved dossier and return a signed link |

## Notifications

File de notifications et préférences par utilisateur.

| Méthode | Chemin | Rôle |
|---|---|---|
| `GET` | `/notifications` | List my notifications |
| `POST` | `/notifications/read-all` | Mark every notification read |
| `POST` | `/notifications/{notification_id}/read` | Mark a notification read |
| `GET` | `/preferences` | Get my notification preferences |
| `PUT` | `/preferences` | Create or replace my notification preferences |

## Clés d'API

Les clés d'API apportées par l'organisation, chiffrées au repos. La clé en clair ne ressort jamais : seuls le fournisseur, les quatre derniers caractères et le résultat du dernier test sont renvoyés.

| Méthode | Chemin | Rôle |
|---|---|---|
| `GET` | `/credentials` | Provider keys for this organisation |
| `PUT` | `/credentials` | Store or replace a provider key |
| `DELETE` | `/credentials/{credential_id}` | Forget a provider key |
| `POST` | `/credentials/{credential_id}/check` | Re-test a stored key |

## Administration

Catalogue de services, rechargement du profil de scoring, re-scoring. `/admin/scoring/reload` ne recharge que le processus API : les workers gardent leur propre cache.

| Méthode | Chemin | Rôle |
|---|---|---|
| `GET` | `/admin/business-domains` | OliveSoft's service catalogue |
| `GET` | `/admin/duplicates` | Recently rejected duplicates |
| `GET` | `/admin/logs` | Query the audit trail |
| `GET` | `/admin/reference-data` | Countries and activities offered by the sources |
| `GET` | `/admin/scoring/profile` | Current scoring profile |
| `POST` | `/admin/scoring/reload` | Reload the scoring profile from disk |
| `POST` | `/admin/scoring/rescore` | Re-score existing tenders |

