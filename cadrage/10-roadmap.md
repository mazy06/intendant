# 10 — Roadmap

> Durées indicatives pour un développeur à temps partiel. **La date du jalon v1 prime sur le périmètre** : en cas de retard, on retire du périmètre. Chaque étape se termine par un livrable démontrable.

## Étape 0 — Préparation, sans code (2 semaines, en parallèle du début de l'étape 1)
- Fixer la date du jalon v1.
- Démarcher des partenaires pour le pilote réel du produit A.
- Spécifier le générateur de groupe fictif (entités, volumes, défauts volontaires).

**Sortie :** date fixée, grille complétée, au moins 3 partenaires contactés.

## Étape 1 — Noyau (≈ 12 semaines)

| Bloc | Contenu | Durée indicative |
|---|---|---|
| 1a. Fondations | Monorepo Python, CI (tests, analyse de sécurité, secrets, licences), configuration hiérarchique (`validate`, `resolve`), import d'annuaire depuis un export SCIM, passerelle LLM (routage, coûts par UO), audit, traces, `docker compose` ; ADR « LangGraph pour l'orchestration, et où il s'arrête » (R7) ; squelette **Angular** (connexion OIDC, client TypeScript généré depuis OpenAPI, lint et tests front en CI) | 3,5 sem. |
| 1b. Données de démo | Générateur du groupe fictif (Odoo + ERPNext, documents FR / DE, défauts, vérité terrain) | 2 sem. |
| 1c. Produit A — factures | Ingestion, extraction, contrôles, doublons, lecture sans LLM des formats de la réforme (Factur-X, UBL, CII) et de XRechnung, interface de validation, brouillons dans Odoo et ERPNext ; **serveur MCP** du produit A, avec les mêmes droits (R3) | 4 sem. + 3 jours |
| 1d. Produit D — minimal | Harness d'évaluation déterministe + suite de sécurité en CI ; console en lecture (UO, configuration effective, coûts, kill switch, audit) | 1 sem. + au fil de l'eau |
| 1e. Démo en ligne | Déploiement de la démo sur **AWS** (région Paris, `eu-west-3`), décrit en Terraform ou OpenTofu : **k3s sur une instance EC2**, application installée par un **chart Helm** ; secrets dans AWS Secrets Manager ; modèles via Amazon Bedrock derrière la passerelle LLM ; environnement arrêté hors démo, budget plafonné (R2) | 1,5 sem. |

**Critères de sortie :**
- Les 3 BU du groupe fictif traitées sans modification de code, 2 ERP, 2 langues.
- Scores d'évaluation publiés, ventilés par langue et par UO ; suite d'injection à 100 %.
- Une surcharge qui assouplit une règle de sécurité est rejetée en CI.
- Une BU supplémentaire ajoutée en moins de 2 jours, chronométré.
- La démo se recrée sur le cloud en une commande (`terraform apply`) et se détruit sans reste.
- Un agent externe (par exemple Claude) consulte les factures et crée un brouillon via le serveur MCP, sans dépasser les droits de son utilisateur.

**Livrables :** README avec démo en une commande et lien vers la démo en ligne, vidéo de 3 minutes, script de démo de 10 minutes, premier article, **kit d'avant-vente** (R4, ≈ 3 jours, voir [09](09-methodologie-client.md) section 9) qui sert aussi à convaincre le partenaire du pilote.

## Étape 2 — Pilote réel du produit A (4 à 6 semaines, en parallèle de l'étape 3)
- Cadrage avec le partenaire (méthodologie [09](09-methodologie-client.md)), mesure de départ, configuration de son pack, mode observation puis brouillons.
- **Chronométrer le temps jusqu'au premier prototype** sur les données du partenaire (R5).
- ROI calculé en **gain net** : temps gagné moins temps de relecture et de correction induit par l'IA (R6).
- Corrections issues du terrain, réinjectées dans le jeu d'évaluation (anonymisées).

**Sortie :** étude de cas avec chiffres avant / après, même modestes. **Plan B** si aucun partenaire : pilote simulé avec un professionnel du métier jouant le client.

## Étape 3 — Produit C, étape C1 Assistant de connaissances (≈ 4 semaines)

> Placée avant le copilote text-to-SQL le 2026-12-10 : le RAG est un besoin plus fréquent que le text-to-SQL dans les déploiements d'agents en entreprise.

- Base de connaissances ajoutée au générateur du groupe fictif : politiques, procédures, FAQ IT / RH par pays, en français et en allemand, avec documents contradictoires, obsolètes et trop partagés, et questions avec passages sources attendus.
- Connecteurs : dossier de fichiers, puis **un seul** connecteur SaaS (SharePoint ou Drive) ; audit des permissions avant indexation.
- Embeddings multilingues locaux (`sentence-transformers`) ou via la passerelle ; indexation dans pgvector, **filtrage par droits au moment de la recherche** (pas seulement à l'affichage), synchronisation des retraits de droits.
- Réponses citées, refus sans source, priorité aux sources de l'UO de l'utilisateur, recherche multilingue.
- Interface web Angular ; Teams ou Slack plus tard.
- Jeu de questions issu du générateur + un jeu public multilingue couvrant le français et l'allemand (par exemple MIRACL, licence à vérifier).

**Critères de sortie :**
- 0 fuite de droits sur le jeu d'isolation ; un droit retiré n'est plus utilisé à la recherche suivante.
- Un salarié de la BU allemande et un salarié du siège obtiennent des sources différentes pour la même question.
- Fidélité aux sources et taux de refus justifié publiés, ventilés par langue et par UO ; suite d'injection indirecte (instructions cachées dans les documents) à 100 %.

**Livrable :** article « RAG avec droits dans un groupe multi-BU ».

> ### Jalon v1 : ≈ 4 à 5 mois
> Noyau multi-BU, produit A déployé chez un vrai partenaire, assistant de connaissances (C1), gouvernance minimale, scores publiés, étude de cas, dossier de cadrage. La suite continue en parallèle.

## Après le jalon v1 (selon le temps disponible)

| Ordre | Contenu | Durée indicative |
|---|---|---|
| 4 | **Socle de contexte et d'intégrations** ([15](15-socle-contexte-agents-integrations.md)) : référentiel d'entités sourcé, mémoire de l'organisation généralisée, garde-fous par action, agents déclarés, connecteurs CRM et Microsoft 365 / Google Workspace, webhooks signés, MCP unifié étendu | 4 sem. |
| 5 | **Produit E1 — agent commercial** ([13](13-produit-commercial.md)) : capture email et agenda, propositions CRM validées, relances, risques, critères de sortie, prévision ; générateur étendu (CRM, emails, transcriptions). Critères : 2 BU, 2 CRM, 2 langues ; 0 envoi externe sans approbation | 5 sem. |
| 6 | **Produit F1 — espace de travail** ([14](14-produit-espace-de-travail.md)) : tâches et projets humains + agents, boîte d'approbations unifiée, routines, Teams et Slack, objets personnalisables | 4 sem. |
| 7 | Produit B — copilote : connecteur `Database`, couche sémantique groupe + surcharges par BU, validation `sqlglot`, droits ligne et colonne par UO, graphiques ; jeu issu du générateur + BIRD ou Spider. Critères : un manager de BU et le contrôleur groupe obtiennent des périmètres différents, 0 requête dangereuse exécutée. Article « text-to-SQL sécurisé dans un groupe multi-BU » | 5 sem. |
| 8 | Produit D complet : LLM juge calibré, rapports comparatifs, circuit d'activation par BU, budgets, registre des traitements IA ; application à `workflow-agent` | 3 sem. |
| 9 | Produit A — contrats : type « contrat », référentiel de positions par pays, alertes d'échéance, jeu CUAD | 3 sem. |
| 10 | Produit C — étapes C2 Support (Zammad natif + mode assistant) et C3 Demandes entrantes | 4 sem. |
| 11 | Produit E2 et F2 : messageries, transcriptions de réunions, brief de compte multi-produits, assistant de réunion, création d'agents par description | 5 sem. |
| 12 | Produit B — reporting de gestion et consolidation | 3 sem. |
| 13 | **SaaS mutualisé** ([16](16-offre-et-saas.md)) : multi-locataire, inscription, diagnostic en 15 minutes, forfaits et crédits, Stripe, centre de confiance, hébergement européen souverain | 6 sem. |
| Backlog | Adaptateurs déclaratifs, agent relais en Rust, déploiement sur EKS, prospection sortante, option G Appels d'offres | — |
| Documenté seulement | Topologie fédérée régionale, réglementations hors UE | — |

## Synthèse

| Étape | Cumul (semaines) | Compétences FDE principales |
|---|---|---|
| 0 Préparation | (parallèle) | Sens produit, prospection, cadrage |
| 1 Noyau | 12 | Architecture déclinable, documents, intégration ERP, sécurité, évaluation, cloud, MCP, avant-vente |
| 2 Pilote réel | (parallèle) | Déploiement client réel, ROI mesuré, communication métier |
| 3 Produit C1 | 16 | RAG en production, droits à la recherche, multilingue |
| **Jalon v1** | **≈ 16 à 21** | — |
| 4 à 6 | + 13 | Moteur de contexte, intégration CRM, agents commerciaux, collaboration humains + agents |
| 7 à 12 | + 23 | Gouvernance des données et text-to-SQL, gouvernance à l'échelle, intégration d'outils hétérogènes, réunions, contrôle de gestion |
| 13 SaaS | + 6 | Multi-locataire, produit en libre-service, modèle économique |

## Risques du projet

| Risque | Parade |
|---|---|
| Retard sur la date du jalon v1 | Revue mensuelle ; on retire du périmètre plutôt que de décaler |
| Aucun partenaire réel | Démarchage dès l'étape 0 ; plan B du pilote simulé |
| Sur-ingénierie du socle | Règle de trois ; composants marqués noyau / extension / backlog dans [01](01-socle-commun.md) |
| Interface qui dévore le temps (risque accru avec Angular) | Une seule bibliothèque de composants, écrans minimaux, client d'API généré plutôt qu'écrit à la main, Teams / Slack quand c'est possible |
| Données de démo trop propres | Catalogue de défauts volontaires du générateur |
| Coûts LLM pendant le développement | Rejeu des appels enregistrés, petits modèles en développement, budgets |
| Démos qui impressionnent sans prouver | Toujours montrer les scores d'évaluation à côté de la démo |
| Périmètre élargi (E, F, SaaS) qui dilue le produit A | E et F seulement après le jalon v1 ; chaque produit livré mesuré avant le suivant ; revue mensuelle (D14) |
| Concurrence frontale avec morphic.io et les CRM | Se différencier par le multi-BU, la preuve (évaluations), l'audit, la souveraineté et le contexte multi-produits ; pas de CRM complet (D20) |
