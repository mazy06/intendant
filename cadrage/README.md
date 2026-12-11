# Dossier de cadrage — Intendant, plateforme d'agents IA déclinable en entreprise

> Statut : **v0.3 — élargi à 6 produits (commercial, espace de travail) et renommé Intendant le 2026-12-11** ; v0.2 : restructuré en 4 produits après une revue critique
> Date : 2026-12-09, révisé le 2026-12-11

## 1. Vision

Construire une **plateforme d'agents IA internes** composée d'un socle commun et de **6 produits métier**, du back-office (documents, données, connaissances, gouvernance) au front-office (commercial) et au travail d'équipe entre humains et agents (élargie le 2026-12-11, D19). Chaque organisation cliente, et chaque business unit (BU) d'un groupe, est décrite par une **configuration héritée** : on adapte la plateforme sans modifier le cœur du code.

**Promesse :** déployer chez un nouveau client un produit utile, sécurisé et mesuré **en moins de 10 jours ouvrés**, puis l'étendre à une nouvelle BU **en moins de 2 jours**.

**Démarche :** le projet est mené comme un déploiement de Forward Deployed Engineer (FDE) : partir d'un problème client concret, le livrer mesuré, puis généraliser ce qui revient. La date du jalon v1 prime sur le périmètre.

## 2. Objectifs

| # | Objectif | Indicateur de réussite |
|---|---|---|
| O1 | Apporter un gain mesurable | Chaque produit publie un ROI **mesuré** (situation de départ, puis résultat), coût total inclus |
| O2 | Être déclinable entre organisations et entre BU | Le groupe fictif (3 BU, 2 pays, 2 ERP, 2 langues) tourne sur le même code ; nouvelle BU activée en moins de 2 jours |
| O3 | Être extensible | Nouvel adaptateur ou nouveau type de document sans toucher au socle |
| O4 | Être sûr par défaut | Zéro écriture sans autorisation explicite ; 100 % des actions tracées ; tests d'injection et d'isolation en CI |
| O5 | Être prouvé | Aucune configuration mise en production sans passer ses évaluations |
| O6 | Prouver le métier de FDE | **Un pilote réel** chez un partenaire, étude de cas, démo, articles |

## 3. Principes directeurs

1. **Cœur stable, bords configurables.** Tout ce qui dépend d'un client ou d'une BU vit dans la configuration, jamais dans le code.
2. **Règle de trois.** On ne généralise dans le socle qu'au deuxième ou troisième besoin identique.
3. **Lecture seule par défaut.** Toute écriture vers un système client est explicite, limitée et validable par un humain.
4. **Humain dans la boucle selon la confiance.** L'automatique ne s'active qu'au-dessus d'un seuil défini par le client et vérifié par les évaluations.
5. **Traçabilité totale.** Chaque réponse est sourcée ; chaque action est journalisée.
6. **Indépendance du modèle.** Un modèle local doit toujours être possible.
7. **Mesure avant opinion.** Les chiffres cibles sont des hypothèses tant qu'ils ne sont pas mesurés.
8. **Simplicité opérationnelle.** `docker compose up` pour la démo et le pilote.

## 4. Périmètre

### Les 6 produits

| Produit | Regroupe | Quand |
|---|---|---|
| [A. Documents](03-produit-documents.md) | Factures, avoirs, commandes ; puis contrats | **Noyau** + pilote réel |
| [B. Données](04-produit-donnees.md) | Copilote text-to-SQL ; puis reporting de gestion | Juste après le jalon v1 |
| [C. Connaissances et demandes](05-produit-connaissances-demandes.md) | Assistant de connaissances, support (ticketing), boîtes partagées | **C1 avant le jalon v1**, C2 et C3 après |
| [D. Gouvernance](06-produit-gouvernance.md) | Évaluations, console | **Minimal dans le noyau**, puis complet |
| [E. Commercial](13-produit-commercial.md) | Agent commercial : échanges captés, CRM à jour, relances, risques, prévisions | Après le jalon v1 |
| [F. Espace de travail](14-produit-espace-de-travail.md) | Tâches et projets humains + agents, approbations unifiées, routines, réunions | Après le jalon v1 |
| *G. Appels d'offres (option)* | Combinaison de A et C | Non planifié |

Le socle s'étend avec un moteur de contexte, une mémoire de l'organisation, des agents déclarés et un catalogue d'intégrations ([15](15-socle-contexte-agents-integrations.md)). L'offre combine déploiement dédié et SaaS mutualisé ([16](16-offre-et-saas.md)).

### Inclus
- Socle commun : configuration hiérarchique, import d'annuaire, passerelle LLM, exécution des étapes, connecteurs, audit, observabilité.
- Groupes multi-BU : arbre d'unités organisationnelles, configuration héritée, cloisonnement, profils réglementaires.
- Générateur de groupe fictif et jeux d'évaluation.
- Méthodologie client, passation, documentation d'exploitation.

### Documenté mais non construit
- Topologie fédérée régionale, filiales hors UE, réglementations hors UE.

### Exclus
- Entraînement ou fine-tuning de modèles.
- Applications mobiles.
- Actions financières automatiques (paiements, virements).
- Mesure de la productivité individuelle des salariés, y compris le classement des commerciaux (E) et les tableaux d'activité nominatifs (F).
- CRM complet concurrent des CRM du marché (D20) ; messagerie et visioconférence propres.

## 5. Sommaire du dossier

| Fichier | Contenu |
|---|---|
| [01-socle-commun.md](01-socle-commun.md) | Architecture, composants (noyau / extension / backlog), format du pack, modèle de données, stack |
| [02-securite-conformite.md](02-securite-conformite.md) | Menaces, risques propres aux LLM, contrôles, RGPD, AI Act, droit du travail, multi-BU |
| [03-produit-documents.md](03-produit-documents.md) | Produit A. Documents |
| [04-produit-donnees.md](04-produit-donnees.md) | Produit B. Données |
| [05-produit-connaissances-demandes.md](05-produit-connaissances-demandes.md) | Produit C. Connaissances et demandes (+ option G) |
| [06-produit-gouvernance.md](06-produit-gouvernance.md) | Produit D. Gouvernance |
| [07-integration-ticketing.md](07-integration-ticketing.md) | Brancher n'importe quel outil de ticketing selon ses capacités |
| [08-qualite-exploitation.md](08-qualite-exploitation.md) | Exigences non fonctionnelles, tests, déploiement, fin de vie des modèles, coûts, licence |
| [09-methodologie-client.md](09-methodologie-client.md) | Déploiement chez un client : cadrage, CSE, ROI et coût total, adoption, vagues, passation |
| [10-roadmap.md](10-roadmap.md) | Étapes, jalon v1, critères de sortie |
| [11-organisation-multi-bu.md](11-organisation-multi-bu.md) | Groupes multi-BU et multi-pays |
| [12-donnees-demonstration.md](12-donnees-demonstration.md) | Groupe fictif, générateur, défauts volontaires, jeux publics |
| [13-produit-commercial.md](13-produit-commercial.md) | Produit E. Commercial |
| [14-produit-espace-de-travail.md](14-produit-espace-de-travail.md) | Produit F. Espace de travail |
| [15-socle-contexte-agents-integrations.md](15-socle-contexte-agents-integrations.md) | Socle : contexte, mémoire, agents, canaux, routines, intégrations, MCP unifié |
| [16-offre-et-saas.md](16-offre-et-saas.md) | Offre : déploiement dédié, SaaS mutualisé, forfaits, crédits, partenaires |
| [archive/](archive/) | Anciennes fiches des 10 modules (v0.1), conservées pour référence |

## 6. Glossaire

| Terme | Définition |
|---|---|
| **Socle** | Code commun à tous les produits et à tous les clients |
| **Produit** | Ensemble cohérent de capacités métier partageant une même mécanique (ex. A. Documents) |
| **Pack client** | Dossier de configuration d'une organisation : mapping d'annuaire, surcharges, types de documents, couche sémantique, prompts, évaluations |
| **Connecteur / adaptateur** | Lien vers un système externe (ERP, GED, ticketing, base) ; interface Python interne, MCP en façade |
| **Jeu de référence** | Entrées avec résultats attendus, servant aux évaluations |
| **Seuil d'automatisation** | Niveau de confiance au-dessus duquel une action est exécutée sans validation humaine |
| **Tenant (locataire)** | Instance isolée d'un client ; dans le SaaS mutualisé, une organisation et son arbre d'UO |
| **Unité organisationnelle (UO)** | Nœud de l'arbre d'un client : groupe, région, entité juridique, BU, site, équipe |
| **Surcharge (overlay)** | Configuration propre à une UO, fusionnée avec la configuration héritée |
| **Modèle canonique** | Format commun d'un objet métier vers lequel chaque système est traduit |
| **Couche sémantique** | Description des données et définitions d'indicateurs partagées (produit B) |
| **Agent** | Déclaration dans le pack : description, sources, outils, garde-fous, canaux, routines ([15](15-socle-contexte-agents-integrations.md)) |
| **Garde-fou** | Pour une action d'un agent dans une UO : autorisé, approbation ou bloqué |
| **Routine** | Tâche d'agent planifiée, déclarée dans le pack |
| **Plan de contrôle / plan de données** | Administration centrale / traitement et stockage, éventuellement par région |

## 7. Registre des décisions

| # | Question | Décision | Statut |
|---|---|---|---|
| D1 | Langages | **Python** pour le socle et les produits. **Rust uniquement pour l'agent relais** (binaire installé chez le client). Le validateur SQL utilise `sqlglot` (révisé le 2026-12-09) | **Validé (2026-12-09)** |
| D2 | Enchaînement des étapes | **Graphes LangGraph** en Python, cantonnés à `infrastructure/orchestration/` ; checkpointer Postgres pour la reprise, `interrupt()` pour la validation humaine ; domaine et application sans LangGraph ; pas de LangChain pour appeler les modèles. ADR à l'étape 1a. Pas de format YAML maison (révisé le 2026-12-10) | **Validé (2026-12-10)** |
| D3 | Base vectorielle | pgvector | **Validé (2026-12-09)** |
| D4 | Mono ou multi-tenant | Une instance par client, modèle de données prêt pour le multi-tenant ; complété par D7. Le SaaS mutualisé (D21) ajoute le multi-locataire, sans changer le déploiement dédié | **Validé (2026-12-09), complété le 2026-12-11** |
| D5 | Interface utilisateur | **Angular** (TypeScript), application séparée dans `frontend/` qui consomme l'API JSON de FastAPI via un client généré depuis OpenAPI ; connexion OIDC avec PKCE ; une seule bibliothèque de composants ; puis Teams / Slack. Remplace HTMX (révisé le 2026-12-10) | **Validé (2026-12-10)** |
| D6 | Premier produit | **A. Documents** (factures), aussi produit du pilote réel | **Validé (2026-12-09)** |
| D7 | Organisation interne d'un client | Arbre d'UO configurable, **importé de l'annuaire**, configuration héritée ; topologie fédérée documentée seulement | **Validé (2026-12-09)** |
| D8 | Données métier entre BU | Modèle canonique par objet + mapping par BU | **Validé (2026-12-09)** |
| D9 | Découpage et ordre | **6 produits** (A à F) + option G ; ordre : noyau (socle, A factures, D minimal) → pilote réel A → **C1 assistant de connaissances** → jalon v1 → socle de contexte et d'intégrations → **E1 commercial** → **F1 espace de travail** → B copilote, D complet, A contrats, C2 et C3, E2 et F2, B reporting → SaaS mutualisé (révisé le 2026-12-11) | **Validé (2026-12-11)** |
| D10 | Intégration des outils tiers | Cadre multi-modes (entrée et sortie choisies selon l'outil, capacités déclarées, dégradation gracieuse). Au début : adaptateurs natifs, webhook + réconciliation, mode assistant. Adaptateurs déclaratifs, pont canonique et agent relais ensuite. Voir [07-integration-ticketing.md](07-integration-ticketing.md) | **Validé (2026-12-09)** |
| D11 | Cible de démonstration | ETI française fictive, 3 BU dont une en Allemagne, Odoo + ERPNext, français + allemand, données dans l'UE. Voir [12-donnees-demonstration.md](12-donnees-demonstration.md) | **Validé (2026-12-09)** |
| D12 | Rôle de MCP | Interfaces Python internes entre produits et connecteurs ; **MCP en façade** pour les agents externes, dès le noyau pour le produit A (précisé le 2026-12-10) | **Validé (2026-12-09)** |
| D13 | Licence | Apache 2.0 | **Validé (2026-12-09)** |
| D14 | Pilotage du calendrier | Date du jalon v1 fixée et tenue ; **revue mensuelle** qui retire du périmètre plutôt que de décaler | **Validé (2026-12-10)** |
| D15 | Partenaire du pilote | Démarcher au moins 3 partenaires dès l'étape 0 ; plan B : un professionnel du métier joue le client | **Validé (2026-12-10)** |
| D16 | Cloud de la démo en ligne | **AWS**, région Paris, Terraform ou OpenTofu, k3s sur EC2 + chart Helm ; Bedrock pour les modèles | **Validé (2026-12-10)** |
| D17 | Stack alignée sur le marché des déploiements d'agents | Adoptés : LangGraph, Angular et TypeScript (D5), Kubernetes (k3s) + Helm, Bedrock et adaptateurs Anthropic / Mistral / compatible OpenAI, embeddings Hugging Face locaux, Langfuse auto-hébergé, source SFTP. Écartés avec raison : autres frameworks d'agents, classes de modèles LangChain, MLflow, entrepôts de données (backlog) | **Validé (2026-12-10)** |
| D18 | Nom du projet | **Intendant** (*Des agents IA qui servent votre organisation, dans le cadre que vous fixez, et vous rendent des comptes*) ; distribution PyPI : `intendant-ai` (`intendant` est pris sur PyPI) ; paquet Python et commande : `intendant`. Remplace « Morphic », déjà exploité par morphic.io ([ADR-0018](../docs/adr/0018-renommage-en-intendant.md)) | **Validé (2026-12-11)** |
| D19 | Périmètre fonctionnel | Reprendre tout ce que propose morphic.io (agent commercial, espace de travail humains + agents, moteur de contexte, savoir de l'organisation, agents déclarés, routines, canaux, catalogue d'intégrations, MCP) en y appliquant nos règles : multi-BU, garde-fous, sources citées, évaluations, audit, souveraineté. Produits E et F, socle [15](15-socle-contexte-agents-integrations.md), **après le jalon v1** ([analyse](../docs/analyses/2026-12-11-comparaison-morphic-io.md)) | **Validé (2026-12-11)** |
| D20 | CRM | **Connecteurs vers le CRM du client** (HubSpot, Salesforce, Pipedrive ; Odoo CRM en démonstration) **+ objets légers** dans l'espace de travail pour qui n'a pas de CRM ; pas de CRM complet | **Validé (2026-12-11)** |
| D21 | Modèle économique | **Déploiement dédié d'abord** (pilote forfaitaire, abonnement par produit et par BU, LLM au réel ou en crédits), **puis SaaS mutualisé** (inscription, forfaits, crédits, Stripe, partenaires) sur cloud européen souverain. Voir [16](16-offre-et-saas.md) | **Validé (2026-12-11)** |

## 8. Points encore ouverts (à traiter à l'étape 0)
- Date du jalon v1 (le principe est validé, voir D14).
- Nom du partenaire du pilote réel (démarchage en cours, voir D15).
- Ajustements de priorités validés et intégrés à la [roadmap](10-roadmap.md). Cloud de la démo en ligne : **AWS** (D16).
