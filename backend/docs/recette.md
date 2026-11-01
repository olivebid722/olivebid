# Protocole de recette

Chaque test est une chose à faire dans l'interface et une chose à voir en
retour. L'ordre des sections est celui du produit : on ne génère pas un
document avant d'avoir figé une sélection.

**94 tests**, répartis en 13 sections.

La plateforme doit tourner — voir « Démarrer en cinq commandes » dans le
[README](../../README.md).

---

## Avant de commencer

**Les tests qui comptent le plus sont ceux où l'on ouvre le fichier
produit**, pas ceux où l'on regarde un compteur. C'est la méthode qui a
trouvé presque tous les défauts sérieux de ce projet. Si l'on ne doit en
passer que trois : F2, D9 et K4.

**Deux sections dépendent d'un modèle de langage.** La section H n'est
vérifiable qu'en partie sans clé — l'édition par prompt répond alors « Le
modèle est indisponible, le texte d'origine est conservé », ce qui est le
comportement attendu. La section K est intestable tant qu'aucune clé n'est
enregistrée pour l'usage `agent`.

**La section M est la plus intéressante sans clé.** Produire un dossier
complet de bout en bout sans modèle, et constater que tout sort, est
l'argument le plus solide du projet.

---

## A — Entrée et navigation

L'accueil, le logo en volume, et la cohérence de la coque.

- [ ] **A1.** Ouvrir `localhost:3000/`
  - **Attendu** — La page d'accueil, sans barre latérale ni en-tête
  - **Échec si** — Le tableau de bord s'affiche : l'accueil n'est plus conditionné à une première visite, il doit sortir à chaque fois
- [ ] **A2.** Regarder le logo en haut de l'entrée, puis bouger la souris horizontalement
  - **Attendu** — L'olive est en volume, se balance lentement et suit le curseur
- [ ] **A3.** Comparer les quatre chiffres des phases à ceux du tableau de bord
  - **Attendu** — Les mêmes des deux côtés — ce sont les compteurs réels de la base, pas des valeurs d'affichage
  - **Échec si** — Deux écrans qui annoncent des totaux différents pour la même phase en inventent au moins un
- [ ] **A4.** Cliquer « Entrer dans la plateforme »
  - **Attendu** — Le tableau de bord, à l'adresse `/tableau-de-bord`
- [ ] **A4b.** Revenir sur `localhost:3000/`
  - **Attendu** — L'accueil de nouveau. Rien n'est mémorisé, donc rien n'est à vider pour recommencer une démonstration
- [ ] **A5.** Cliquer le logo OliveSoft en haut de la barre latérale
  - **Attendu** — Retour à l'entrée
- [ ] **A6.** Recharger `/bienvenue` et appuyer sur `Entrée` sans rien cliquer
  - **Attendu** — Entre dans la plateforme
- [ ] **A7.** Aller sur `/admin/cles`, puis sur `/admin/gabarits`
  - **Attendu** — Un seul élément de menu actif à la fois
  - **Échec si** — Si « Administration » s'allume en même temps que « Clés d'API », la correction n'est pas déployée
- [ ] **A8.** Basculer le thème (bouton en haut à droite) sur plusieurs écrans
  - **Attendu** — Le fond de l'entrée, le logo et les textes suivent le thème dans les deux sens
- [ ] **A9.** Réduire la fenêtre à ~390 px de large et parcourir chaque écran
  - **Attendu** — Aucun défilement horizontal, les cartes passent en une colonne

## B — Détection — veille automatisée

La collecte sur les portails, son suivi et sa planification. C'est l'entrée du pipeline.

- [ ] **B1.** Ouvrir « Sources & santé »
  - **Attendu** — Trois cartes : `seed` et `tuneps` en *opérationnel*, `j360` avec une raison lisible et non un code brut
  - **Échec si** — Si « Fixture — source locale déterministe » réapparaît, le registre recharge un connecteur de test
- [ ] **B2.** « Lancer un scraping » → choisir `seed` → lancer
  - **Attendu** — Un job apparaît, passe de *running* à *succeeded*, et les compteurs de la source bougent
- [ ] **B3.** Relancer immédiatement le même scraping
  - **Attendu** — Les éléments déjà vus comptent comme doublons, pas comme nouveaux
- [ ] **B4.** Lancer un scraping `tuneps` avec les cinq lignes de service cochées (réseau requis)
  - **Attendu** — La collecte rend la main en 5 à 6 minutes au plus, avec les avis trouvés dans ce délai
  - **Échec si** — Si elle dépasse 9 minutes ou reste bloquée en *en cours*, le budget de scraping n'est pas appliqué
- [ ] **B5.** Déplier cette collecte et lire son statut
  - **Attendu** — *partielle* en ambre, et la ligne « ⚠ Temps imparti écoulé — résultat partiel »
  - **Échec si** — Si elle s'annonce *terminée*, elle prétend avoir parcouru les 25 mots-clés alors qu'elle s'est arrêtée au onzième — et le lecteur en conclut que le portail ne publie presque rien
- [ ] **B6.** Pendant qu'une collecte tourne, cliquer « Arrêter » sur sa carte
  - **Attendu** — Le job passe à *annulée* ; ce qui était déjà ingéré est conservé
- [ ] **B7.** Regarder les statuts affichés sur les cartes de tâches
  - **Attendu** — *en cours*, *terminée*, *échec* — pas `running` ni `succeeded`
- [ ] **B8.** « Planifications » → créer une planification sur `seed`
  - **Attendu** — Elle apparaît avec sa prochaine exécution
- [ ] **B9.** La déclencher à la main, puis la désactiver, puis la supprimer
  - **Attendu** — Les trois actions prennent effet immédiatement dans la liste
- [ ] **B10.** « Import manuel » → déposer un PDF ou un HTML d'avis
  - **Attendu** — L'avis est extrait, scoré, et apparaît dans « Appels d'offres »
- [ ] **B11.** Ouvrir « Notifications » et régler les préférences
  - **Attendu** — Les critères sont modifiables et la liste reflète les détections pertinentes

## C — Scoring et explicabilité

Le cœur de l'intelligence RFP : pourquoi cet avis a ce score, et pourquoi celui-là est écarté.

- [ ] **C1.** Ouvrir un avis très pertinent dans « Appels d'offres »
  - **Attendu** — Le détail montre le score global et le détail critère par critère
- [ ] **C2.** Ouvrir un avis « Hors périmètre »
  - **Attendu** — La raison est nommée : le verrou de domaine métier, pas un score bas
  - **Échec si** — Un avis hors périmètre sans explication est un défaut : c'est la décision la plus contestée par un commercial
- [ ] **C3.** Trier par score, puis par échéance, dans les deux sens
  - **Attendu** — Le tri s'applique côté serveur et la flèche de l'en-tête suit
- [ ] **C4.** Filtrer par bande (Très pertinent / Pertinent / Peu pertinent) et décocher « Uniquement ouverts »
  - **Attendu** — Les 3 avis archivés réapparaissent
- [ ] **C5.** Rechercher par objet, acheteur ou référence
  - **Attendu** — La recherche ignore la casse et les accents
- [ ] **C6.** Administration → onglet Scoring
  - **Attendu** — Profil `olivesoft-default · v2026.5`, six critères pondérés, libellés en français
- [ ] **C7.** Cliquer « Recharger depuis le disque »
  - **Attendu** — Confirmation de rechargement
- [ ] **C8.** Cliquer « Re-scorer les appels d'offres »
  - **Attendu** — Les répartitions du tableau de bord se recalculent
- [ ] **C9.** Administration → onglet Doublons
  - **Attendu** — Les avis vus sur plusieurs portails sont groupés
- [ ] **C10.** Administration → onglet Journal
  - **Attendu** — Le journal d'audit liste les actions avec leur auteur et leur horodatage

## D — Rapprochement de profils

L'appariement consultants / exigences, avec et sans appel d'offres de départ.

- [ ] **D1.** « Import des CV » → déposer un CV (PDF, DOCX ou HTML)
  - **Attendu** — Nom, postes et compétences extraits ; le CV apparaît dans la liste
- [ ] **D2.** Déposer un CV illisible ou vide
  - **Attendu** — Refus explicite, et le reste du corpus n'est pas affecté
- [ ] **D3.** Supprimer un CV, puis le rechercher dans « Recherche de profils »
  - **Attendu** — Il ne remonte plus : la suppression retire aussi les passages indexés
  - **Échec si** — Un CV effacé qui reste consultable n'est pas effacé — c'est un défaut RGPD, pas un défaut d'affichage
- [ ] **D4.** « Recherche de profils » → décrire un besoin en texte libre
  - **Attendu** — Un classement sort, chaque profil avec son score et ses points d'appui
- [ ] **D5.** Cocher une technologie puis relancer
  - **Attendu** — Les technologies cochées sont *obligatoires* : un profil qui ne l'a pas disparaît du classement
- [ ] **D6.** Cocher un niveau d'études et une langue
  - **Attendu** — Ces critères font monter au classement sans exclure personne
- [ ] **D7.** « Depuis une fiche de poste » → déposer un fichier de poste
  - **Attendu** — Les critères se pré-remplissent à partir du document
- [ ] **D8.** Depuis « Appels d'offres », cliquer « Classer les profils » sur un avis data ou Salesforce
  - **Attendu** — Classement des 14 CV avec, pour chacun, ce qui le rapproche des exigences
- [ ] **D9.** Faire le même classement sur un avis hors domaine (ex. travaux, toiture)
  - **Attendu** — Aucun profil retenu, et la raison est dite
  - **Échec si** — Un classement qui remonte des consultants data sur un marché de couverture est le défaut le plus visible en démonstration

## E — Sélection et verrou humain

La décision reste à une personne. C'est l'exigence que le reste du produit protège.

- [ ] **E1.** Depuis un classement, figer une sélection
  - **Attendu** — La sélection apparaît dans « Sélections & documents », avec le classement capturé
- [ ] **E2.** Ouvrir la sélection et décider candidat par candidat
  - **Attendu** — Retenu / écarté se marquent individuellement et sont tracés
- [ ] **E3.** Laisser volontairement un candidat sans décision, puis valider
  - **Attendu** — Il reste *sans décision* — « non retenu » n'est pas « refusé »
- [ ] **E4.** Valider la sélection
  - **Attendu** — La sélection passe à *validé* et porte le nom du validateur
- [ ] **E5.** Tenter de modifier une décision après validation
  - **Attendu** — Refus explicite, pas une modification silencieuse
- [ ] **E6.** Dans la liste des dossiers, comparer deux sélections portant le même appel d'offres
  - **Attendu** — Heure et identifiant court les distinguent (ex. 10:27 · c1c875)
- [ ] **E7.** Tenter de figer une sélection sans aucun candidat retenu
  - **Attendu** — Refus clair, pas une erreur serveur

## F — Génération documentaire

La sortie du produit. Le test réel est d'ouvrir le fichier, pas de regarder le compteur.

- [ ] **F1.** Depuis un dossier validé, produire un CV adapté
  - **Attendu** — Un `.docx` est produit à partir du gabarit `cv_olivesoft`
- [ ] **F2.** Ouvrir ce CV et le comparer au CV d'origine
  - **Attendu** — Aucune technologie, aucun acronyme et aucune année qui ne figurent pas dans le CV source
  - **Échec si** — Une compétence inventée dans un CV envoyé à un client est la faute la plus grave que ce produit puisse commettre
- [ ] **F3.** Produire la matrice de conformité et l'ouvrir
  - **Attendu** — Taux de couverture, et pour chaque ligne la preuve qui l'appuie
- [ ] **F4.** Vérifier une exigence non couverte dans la matrice
  - **Attendu** — Elle est marquée non couverte plutôt qu'omise du tableau
- [ ] **F5.** Produire la lettre d'accompagnement
  - **Attendu** — Elle n'affirme rien qui ne soit pas dans le dossier
- [ ] **F6.** Produire la fiche consultant
  - **Attendu** — Un `.docx` par consultant retenu
- [ ] **F7.** Produire la proposition commerciale
  - **Attendu** — Un `.pptx` à la charte, avec les références rappelées et l'équipe
- [ ] **F8.** Regarder un document encore en brouillon
  - **Attendu** — Il porte une marque de brouillon et sa provenance (gabarit, version, dossier)
- [ ] **F9.** Approuver un document, puis tenter de le régénérer
  - **Attendu** — Approuvé, il est verrouillé
- [ ] **F10.** Rejeter un document
  - **Attendu** — Le rejet est tracé et le document reste lisible

## G — Export multi-format

Exigence explicite du cahier des charges : la proposition doit sortir en plusieurs formats.

- [ ] **G1.** Télécharger la proposition commerciale en `.pptx`
  - **Attendu** — S'ouvre dans PowerPoint ou LibreOffice, textes éditables
- [ ] **G2.** Télécharger la même proposition en `.pdf`
  - **Attendu** — Mise en page 16:9, contenu identique
- [ ] **G3.** Ouvrir les deux côte à côte
  - **Attendu** — Le PDF est un rendu depuis le même contexte, pas une conversion dégradée du `.pptx`
- [ ] **G4.** Exporter le dossier complet depuis la page du dossier
  - **Attendu** — Une archive contenant toutes les pièces produites et le journal d'audit
- [ ] **G5.** Télécharger un gabarit depuis « Gabarits »
  - **Attendu** — Le bouton annonce la vraie extension — `.pptx` pour la proposition, `.docx` pour le reste

## H — Édition des slides par prompt

Reformuler un champ du deck en langage naturel, avec un garde-fou sur ce qui n'est pas reformulable.

- [ ] **H1.** Ouvrir une proposition en brouillon et le panneau d'édition
  - **Attendu** — Quatre champs seulement sont proposés : titre de l'offre, compréhension, approche, résumé d'équipe
- [ ] **H2.** Donner une instruction sur l'un de ces champs *(sans modèle)*
  - **Attendu** — Sans modèle disponible : « Le modèle est indisponible — le texte d'origine est conservé ». Le texte n'est pas perdu
- [ ] **H3.** Vérifier qu'aucun champ de références, de résultats ou de taux de couverture n'est éditable
  - **Attendu** — Ces valeurs viennent d'enregistrements et d'un calcul, et le panneau ne les propose pas
- [ ] **H4.** Avec une clé de modèle qui répond : reformuler « approche » et relire la slide *(clé requise)*
  - **Attendu** — Le texte change, et la reformulation n'introduit aucune technologie absente du dossier

## I — Base de connaissances — références projets

Le troisième corpus. Une proposition tire ses preuves des projets déjà livrés avant d'en tirer des CV.

- [ ] **I1.** Ouvrir « Références projets »
  - **Attendu** — 8 fiches, filtrables par ligne de service
- [ ] **I2.** Filtrer sur « Salesforce Ecosystem » puis revenir à « Toutes »
  - **Attendu** — Le filtre s'applique et se lève
- [ ] **I3.** Ajouter une référence via « + Ajouter une référence »
  - **Attendu** — Le formulaire demande explicitement les droits de nommage du client
- [ ] **I4.** Créer une référence en laissant le client anonyme
  - **Attendu** — Elle est acceptée et s'affiche comme *client anonyme*
- [ ] **I5.** Ouvrir un appel d'offres data et regarder les références rappelées
  - **Attendu** — Les missions comparables remontent par similarité, avec leur score
- [ ] **I6.** Faire le même rappel sur un avis hors domaine
  - **Attendu** — Rien ne remonte : le seuil est plus strict que celui de la recherche de texte
- [ ] **I7.** Supprimer une référence créée pour le test
  - **Attendu** — Elle disparaît de la liste et des rappels

## J — Gabarits de documents

Ajouter un format imposé par un client doit être un dépôt de fichier, pas une livraison de code.

- [ ] **J1.** Ouvrir « Gabarits » et déplier « Variables disponibles » pour chaque type
  - **Attendu** — Le catalogue liste les noms à écrire entre accolades, et marque celles qui ne sont pas encore alimentées
- [ ] **J2.** Déposer un `.docx` contenant des variables du catalogue
  - **Attendu** — Accepté, avec le nombre de variables reconnues
- [ ] **J3.** Déposer un `.docx` contenant une variable inventée
  - **Attendu** — Refusé *au dépôt*, et le message nomme la variable fautive
  - **Échec si** — Un gabarit accepté ici mais qui casse au moment de produire un dossier est le pire des deux mondes
- [ ] **J4.** Redéposer un gabarit avec la même clé
  - **Attendu** — Une v2 est créée, la v1 reste lisible
- [ ] **J5.** Retirer un gabarit, puis cocher « afficher les versions retirées »
  - **Attendu** — Il réapparaît marqué *retiré* : un document déjà produit avec lui doit rester explicable
- [ ] **J6.** Déposer un `.docx` là où un `.pptx` est attendu (type « Proposition commerciale »)
  - **Attendu** — Refus avant l'envoi : le sélecteur de fichier n'accepte que la bonne extension

## K — Agent de recherche prospect

Un agent qui choisit ses actions pour constituer un dossier sur l'acheteur. Il lui faut un modèle capable d'appeler des outils.

- [ ] **K1.** Enregistrer une clé pour l'usage « Agent de recherche prospect » dans « Clés d'API » *(préalable)*
  - **Attendu** — Le test de la clé passe
- [ ] **K2.** Lancer l'agent sur un appel d'offres dont l'acheteur est une vraie entreprise *(clé requise)*
  - **Attendu** — Un dossier se constitue en 20 à 60 s, avec la trace des actions de l'agent
- [ ] **K3.** Dérouler la trace
  - **Attendu** — Chaque fait est rattaché à la page qui le confirme
- [ ] **K4.** Lancer l'agent sur un acheteur qui n'existe pas *(clé requise)*
  - **Attendu** — Zéro fait et le motif `entity_not_found` — l'agent ne rapporte pas les faits d'une entreprise au nom voisin
  - **Échec si** — Un agent qui attribue à un acheteur les faits d'un homonyme produit une proposition fausse et crédible

## L — Clés d'API apportées par l'organisation

Le différenciateur : on colle ses propres clés et la plateforme bascule dessus, sans redémarrage et sans toucher un fichier.

- [ ] **L1.** Ouvrir « Clés d'API »
  - **Attendu** — Trois usages distincts : modèle de la plateforme, agent, recherche web
- [ ] **L2.** Regarder une clé enregistrée
  - **Attendu** — Seuls les quatre derniers caractères sont visibles ; la clé n'est jamais réaffichée en clair
- [ ] **L3.** Vérifier le fournisseur affiché dans le formulaire sous une clé active
  - **Attendu** — Il correspond à la clé enregistrée, pas au premier de la liste
  - **Échec si** — S'il affiche `openai` sous une clé `openrouter`, enregistrer bascule le fournisseur en silence
- [ ] **L4.** Cliquer « Retester » sur la clé du modèle
  - **Attendu** — Le résultat du test s'affiche tel quel, y compris quand il est négatif
- [ ] **L5.** Coller une clé manifestement invalide et enregistrer
  - **Attendu** — Le test échoue et le dit, sans casser la configuration existante
- [ ] **L6.** Supprimer une clé puis recharger la page
  - **Attendu** — L'usage repasse à « aucune clé » et la plateforme retombe sur l'environnement, puis sur le déterministe

## M — Dégradation et résilience

Ce qu'un jury cherche vraiment : ce que fait le produit quand une dépendance tombe.

- [ ] **M1.** Sans modèle disponible, produire un dossier complet de bout en bout
  - **Attendu** — Les documents sortent quand même par le chemin déterministe
  - **Échec si** — Si une pièce manque sans explication, le repli n'en est pas un
- [ ] **M2.** Comparer un CV adapté produit sans modèle à un autre produit avec
  - **Attendu** — Les deux sont utilisables ; l'un est reformulé, l'autre non
- [ ] **M3.** Ouvrir `localhost:3000/api/health/ready`
  - **Attendu** — `base de données`, `broker` et `stockage` tous à `ok`, avec leur latence
- [ ] **M4.** Regarder le pied de la barre latérale sur n'importe quel écran
  - **Attendu** — « Système opérationnel » et la version — en français, pas *healthy*
- [ ] **M5.** Couper le réseau et lancer un scraping sur `tuneps`
  - **Attendu** — Le job échoue proprement, la source passe en dégradé avec une raison, et le disjoncteur s'ouvre
- [ ] **M6.** Rétablir le réseau et relancer
  - **Attendu** — La source revient en opérationnel

