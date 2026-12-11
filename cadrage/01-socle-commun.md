# 01 — Socle commun

## 1. Rôle et règle de construction

Le socle fournit tout ce dont un produit a besoin **sans connaître le client** : appel aux modèles, enchaînement des étapes, accès aux systèmes externes, sécurité, traçabilité et mesure.

**Règle de trois :** une capacité n'entre dans le socle que lorsqu'au moins deux produits ou deux clients en ont besoin de la même façon. Avant cela, elle vit dans le produit. Chaque composant ci-dessous indique **quand** il est construit : *noyau*, *extension* ou *backlog*.

## 2. Architecture logique

```
                 Utilisateurs (web, Teams/Slack, API, email)
                                  │
                        ┌─────────▼─────────┐
                        │  Passerelle API   │  SSO, quotas, droits par UO
                        └─────────┬─────────┘
       ┌──────────────────────────┼──────────────────────────┐
       │                       PRODUITS                       │
       │  A. Documents · B. Données · C. Connaissances et     │
       │  demandes · D. Gouvernance                           │
       └──────────────────────────┬──────────────────────────┘
   ┌──────────────┬───────────────┼──────────────┬──────────────────┐
   │ Exécution    │ Passerelle    │ Connecteurs  │ Service de        │
   │ des étapes   │ LLM           │ (interfaces  │ connaissances     │
   │ (Python,     │ (routage,     │ Python ;     │ (produit C)       │
   │ validation   │ coûts,        │ MCP en       │                   │
   │ humaine)     │ garde-fous)   │ façade)      │                   │
   └──────────────┴───────────────┴──────────────┴──────────────────┘
   ┌──────────────────────────────────────────────────────────────────┐
   │ Transverse : configuration hiérarchique · annuaire · secrets ·    │
   │ audit · observabilité (OpenTelemetry) · file de tâches            │
   └──────────────────────────────────────────────────────────────────┘
                 Postgres (+pgvector) · stockage objet · Redis
```

## 3. Composants

### 3.1 Configuration hiérarchique (noyau)
- Lit le pack du client, le valide contre un **JSON Schema versionné**, résout variables d'environnement et références de secrets (`vault://`, `env://`).
- Charge l'arbre des unités organisationnelles (UO) et les surcharges ; calcule la **configuration effective** de chaque UO : le niveau le plus bas l'emporte, sauf pour la sécurité où **le plus restrictif l'emporte**, et sauf valeurs verrouillées. Détail dans [11-organisation-multi-bu.md](11-organisation-multi-bu.md).
- Refuse de démarrer si le pack est invalide, avec un message précis.
- Commandes : `cli pack validate`, `cli pack resolve --ou …` (configuration effective et origine de chaque valeur). `cli pack diff` en extension.

### 3.2 Synchronisation de l'annuaire (noyau minimal, extension complète)
- Écrire à la main l'arbre et les utilisateurs d'un grand groupe n'est pas réaliste : l'arbre des UO et les rattachements des utilisateurs sont **importés** depuis l'annuaire (Entra ID, Google Workspace via SCIM ou groupes) ou le SIRH.
- Le pack ne contient que le **mapping** (quel groupe ou attribut de l'annuaire correspond à quelle UO) et les **surcharges** de configuration.
- Noyau : import d'un fichier d'export SCIM (produit par le générateur de démonstration). Extension : synchronisation périodique avec un vrai annuaire.

### 3.3 Passerelle LLM (noyau)
- Interface unique : `complete()`, `structured()` (sortie validée par schéma Pydantic), `embed()`.
- **Routage par tâche, par niveau de confidentialité et par région** défini dans la configuration effective de l'UO.
- Repli sur un modèle secondaire en cas d'erreur ; comptage des jetons et du **coût par UO, produit et utilisateur** ; budgets avec coupure.
- Garde-fous : séparation stricte instructions / données, masquage des données personnelles, validation de schéma en sortie.
- Cache et rejeu des appels enregistrés pour les tests (extension).

### 3.4 Exécution des étapes (noyau)
- Les enchaînements d'étapes (« workflows ») sont des **graphes LangGraph** écrits en Python, sans format déclaratif maison (décision D2 révisée le 2026-12-10).
- **Où vit LangGraph :** uniquement dans `infrastructure/orchestration/` de chaque contexte. Les nœuds du graphe sont minces : ils appellent les cas d'usage de la couche application, qui restent en Python pur et testables sans LangGraph. Le domaine, l'application et les entrypoints n'importent jamais `langgraph` (règle vérifiée en CI).
- Chaque exécution est **persistée** par le checkpointer Postgres de LangGraph (reprise après panne, rejouable pour le débogage) ; l'identifiant de fil LangGraph est l'identifiant du `Run`. Chaque étape est tracée.
- Étape de **validation humaine** : le graphe se met en pause avec `interrupt()`, une tâche est créée dans une file avec délai et escalade, et la décision reprend le graphe. Les entrypoints passent par un port `WorkflowRunner` (`start`, `resume`) implémenté dans l'orchestration.
- **Pas de LangChain pour appeler les modèles** : les nœuds passent par la passerelle LLM (routage, coûts par UO, modèle local). Seul `langchain_core`, dépendance de LangGraph, est présent.
- Idempotence : chaque action d'écriture porte une clé d'idempotence.
- Ce qui varie selon le client (seuils, circuits de validation, plafonds) reste **dans la configuration**, pas dans le code des étapes.
- Un format déclaratif ou un moteur dédié (Temporal) ne sera envisagé que si des non-développeurs doivent modifier les enchaînements ou si des traitements de très longue durée l'exigent. Le choix de LangGraph est justifié par un ADR à l'étape 1a.

### 3.5 Connecteurs
> Le moteur de contexte, la mémoire de l'organisation, les agents déclarés, les canaux, les routines, le catalogue d'intégrations et le serveur MCP unifié sont décrits dans [15-socle-contexte-agents-integrations.md](15-socle-contexte-agents-integrations.md) (ajouté le 2026-12-11).

- **Interfaces Python internes** par catégorie ; les produits appellent ces interfaces directement (décision D12).
- **MCP en façade** : les connecteurs et les produits peuvent être exposés comme serveurs MCP pour des agents externes (Claude, outils du client), avec les mêmes contrôles de droits. **Noyau** pour le produit A (consultation des factures, création de brouillons), **extension** pour les autres produits.
- Chaque adaptateur **déclare ses capacités** (`read`, `write`, et capacités métier) ; l'écriture doit être autorisée explicitement par la configuration ; les produits se dégradent proprement si une capacité manque.
- **Tests de contrat** communs par catégorie.

| Catégorie | Opérations minimales | Noyau | Extension | Backlog |
|---|---|---|---|---|
| `DocumentSource` | lister, lire, surveiller | Dossier, email IMAP | SharePoint, Google Drive, SFTP | — |
| `ERP` | rechercher fournisseur et commande, créer un brouillon de facture | **Odoo, ERPNext** | Pennylane, Dolibarr | SAP |
| `Database` | décrire le schéma, requête en lecture | — | Postgres, MySQL | BigQuery, Snowflake, Databricks, SQL Server |
| `KnowledgeBase` | lister, lire, détecter les changements | — | Markdown, Confluence ou Notion, SharePoint | — |
| `TicketSystem` | événements, lire, commenter, statut, assigner (selon capacités) | — | Zammad (natif) + mode assistant | Autres natifs, adaptateurs déclaratifs, agent relais |
| `Messaging` | envoyer, recevoir | — | Teams ou Slack, Microsoft 365 / Google Workspace | — |
| `CRM` | comptes, contacts, opportunités : lire, proposer une mise à jour | — | HubSpot, Salesforce, Pipedrive, Odoo CRM (produit E) | Autres CRM |
| `Calendar` | lire les rendez-vous, créer après approbation | — | Microsoft 365, Google Workspace | — |
| `MeetingTranscript` | lister, lire une transcription | — | Fireflies, Gong, import générique ; transcription locale | Autres outils de réunion |
| `Chat` | recevoir, répondre, demander une approbation | — | Teams, Slack (produit F) | Telegram, WhatsApp Business |
| `ProjectTool` / `Finance` | lire, créer selon capacités | — | — | Jira, Linear, Notion ; Stripe, Pennylane, Xero |

- Modes d'intégration multiples (webhook, polling, proxy, agent relais, email, fichiers, mode assistant) : cadre détaillé pour le ticketing dans [07-integration-ticketing.md](07-integration-ticketing.md), réutilisable pour les autres catégories.

### 3.6 Service de connaissances (extension, avec le produit C)
- Ingestion : texte, découpage, métadonnées (source, UO propriétaire, date, langue, droits), embeddings.
- Synchronisation incrémentale, suppression des documents retirés, **synchronisation des retraits de droits**.
- Recherche hybride (vectorielle + plein texte) avec reclassement, multilingue.
- **Filtrage par droits à la recherche** : un utilisateur ne retrouve jamais un passage qu'il ne peut pas lire à la source.

### 3.7 Transverse (noyau)
- **Audit** : journal en ajout seul, chaîné par hash, exportable vers le SIEM du client.
- **Observabilité** : traces OpenTelemetry de bout en bout, métriques, logs structurés et masqués.
- **File de tâches** : traitements asynchrones avec reprise.
- **Secrets** : jamais en clair dans le pack ; coffre, gestionnaire du cloud ou variables d'environnement.

## 4. Format du pack client

```
packs/<tenant>/
├── pack.yaml              # configuration du groupe (base)
├── directory.yaml         # mapping annuaire → UO, rôles
├── overlays/              # surcharges par UO, ne contenant que ce qui diffère
│   ├── exemple-france/
│   │   ├── _entite.yaml
│   │   └── bu-services.yaml
│   └── exemple-deutschland.yaml
├── document_types/        # produit A : schémas, règles, seuils, actions par type
├── semantic/              # produit B : tables, glossaire, indicateurs, exemples
├── canonical/             # mappings des systèmes de chaque BU vers les modèles canoniques
├── prompts/               # surcharges de prompts versionnées
├── regulatory/            # profils réglementaires référencés par les UO
├── evals/                 # jeux de référence propres au client
└── README.md              # contexte, interlocuteurs, contraintes
```

**Ordre de fusion :** valeurs par défaut du produit → pack groupe → surcharges des UO de la racine vers la feuille → variables d'environnement.

**Modèles canoniques :** un format commun par objet métier (facture, fournisseur, commande, contrat, indicateur, ticket). Chaque connecteur traduit le format de son système vers ce modèle (décision D8). C'est ce qui permet à un produit de fonctionner à l'identique avec Odoo et ERPNext, et au groupe de consolider.

## 5. Points d'extension

| Besoin d'un nouveau client ou d'une nouvelle BU | Ce qu'on fait | Code du socle modifié ? |
|---|---|---|
| Autre ERP, GED ou outil de ticketing | Nouvel adaptateur | Non |
| Autre type de document | Nouveau type dans `document_types/` | Non |
| Autres indicateurs | Couche sémantique | Non |
| Autres seuils, plafonds, circuits de validation | Configuration de l'UO | Non |
| Autre modèle LLM ou contrainte de région | Configuration de l'UO | Non |
| Autres rôles ou organisation | Mapping annuaire + surcharges | Non |
| Nouveau cas d'usage | Nouvelle capacité dans un produit, ou nouveau produit | Non (utilise les interfaces du socle) |

Si un besoin oblige à modifier le socle, c'est un **signal d'architecture** : on l'inscrit au registre des décisions avant de coder.

## 6. Modèle de données transverse (simplifié)

| Entité | Champs clés |
|---|---|
| `Tenant` | id, nom, version du pack, statut |
| `OrgUnit` | id, tenant, parent, type, pays, langue, fuseau, devise, région de résidence, profil réglementaire, centre de coût, identifiant dans l'annuaire |
| `User` | id, tenant, identité SSO, rattachements aux UO (synchronisés) |
| `RoleAssignment` | utilisateur, rôle, UO de portée, héritage aux UO enfants |
| `ProductActivation` | produit, UO, statut (disponible, pilote, actif, suspendu), validé par, date |
| `Run` | id, tenant, UO, produit, enchaînement, statut, coût, durée, version du prompt, modèle, région d'exécution |
| `Step` | id, run, type, entrée (hachée ou masquée), sortie, statut |
| `ReviewTask` | id, run, assigné, échéance, décision, commentaire |
| `AuditEvent` | id, horodatage, acteur, action, ressource, hash précédent |
| `Document` / `Chunk` | source, UO propriétaire, région de stockage, droits, langue, empreinte, embedding |
| `ShareGrant` | UO source, UO bénéficiaire, ressource, validé par, expiration |
| `EvalRun` | jeu, version, scores par langue et par UO, verdict |

Toutes les entités portant des données métier sont rattachées à une UO : filtrage des droits, résidence et attribution des coûts.

## 7. Stack

| Couche | Choix | Remarque |
|---|---|---|
| Langage | **Python 3.12**, FastAPI, Pydantic v2 | Socle et produits |
| Langage (ciblé) | **Rust**, uniquement pour l'agent relais | Binaire unique installé chez le client, construit en backlog (décision D1 révisée) |
| Validation SQL | `sqlglot` | Analyse et validation de l'arbre syntaxique |
| Base | Postgres 16 + pgvector | Une seule base à opérer |
| Orchestration | **LangGraph**, checkpointer Postgres | Cantonné à `infrastructure/orchestration/` (D2) |
| Fournisseurs de modèles | Anthropic, Mistral, Amazon Bedrock, adaptateur compatible OpenAI (couvre Ollama et vLLM en local) | Tous derrière la passerelle LLM |
| Embeddings locaux | `sentence-transformers` (Hugging Face), modèle multilingue | RAG sans fournisseur externe |
| File de tâches | Redis + Arq | — |
| Connecteurs externes | SDK MCP (façade) | Noyau (produit A), extension (autres) |
| OCR et lecture de documents | Docling, Tesseract, ou vision du LLM | Factur-X / XRechnung lus sans LLM |
| Observabilité | OpenTelemetry + **Langfuse auto-hébergé** ; Grafana en extension | LangSmith branchable si un client l'exige |
| Interface | **Angular** (TypeScript), une seule bibliothèque de composants (Angular Material), client TypeScript généré depuis l'OpenAPI de FastAPI, connexion OIDC + PKCE (D5) | Aucune règle métier ni contrôle de droits côté navigateur : tout est vérifié par l'API. Teams / Slack privilégiés quand c'est possible |
| ERP de démonstration | Odoo, ERPNext en conteneurs | Open source |
| Déploiement | Docker Compose (démo locale, pilote) ; démo en ligne sur **AWS** : Terraform ou OpenTofu, k3s sur une instance EC2, **chart Helm** (noyau) | EKS seulement en production |
