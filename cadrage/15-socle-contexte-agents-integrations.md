# 15 — Socle : contexte, mémoire, agents et intégrations

> Ajouté le 2026-12-11 : ce que morphic.io appelle « Morphic Core » (ingestion de données, ontologie et moteur de contexte, agents, savoir tribal, serveur MCP, place de marché d'intégrations), repris avec nos règles. La **règle de trois** de [01](01-socle-commun.md) s'applique : chaque capacité entre dans le socle au moment où un deuxième produit en a besoin. La colonne « Quand » le dit.

## 1. Vue d'ensemble

| Capacité | Rôle | Premier besoin | Quand |
|---|---|---|---|
| Référentiel d'entités (moteur de contexte) | Comptes, personnes, opportunités, documents, tâches reliés, chaque valeur sourcée | E1 (avec A et C1) | Avant E1 |
| Mémoire de l'organisation | Décisions et corrections humaines réutilisées par les agents | A (S18, mémoire fournisseur) | Noyau léger en A, généralisée avant E1 |
| Garde-fous par action | Autorisé / approbation / bloqué, par agent, action et UO | A, E, F | Lecture en console S23, généralisée avant E1 |
| Agents déclarés | Un agent = description, sources, outils, garde-fous, canaux, routines | E1, F1 | Avant E1 ; création par description en F2 |
| Canaux | Web, email, Teams, Slack, Telegram, WhatsApp Business | F1, E2 | Teams / Slack avec F1 |
| Routines | Planificateur déclaré dans le pack | A (relève), E, F | Avec F1 |
| Catalogue d'intégrations | Connecteurs par catégorie, capacités déclarées, webhooks | E1 | Progressif |
| Serveur MCP unifié | Tous les produits exposés avec les droits de l'utilisateur | A (S20) | S20, étendu à chaque produit |

## 2. Référentiel d'entités (moteur de contexte)
- Entités canoniques partagées : organisation, UO, personne, compte (client, fournisseur, partenaire), opportunité, document, contrat, ticket, tâche, réunion ; relations typées entre elles.
- **Chaque valeur porte son origine** (connecteur, enregistrement source, date de lecture) et **hérite des droits de la source** : un utilisateur ne voit une valeur que s'il a le droit sur son origine. C'est notre principe « chaque réponse est sourcée », étendu aux données.
- Résolution d'identité : rapprochement des doublons (même SIREN, même domaine email, même IBAN), toujours explicable, et fusion validée par un humain au-delà d'un seuil.
- Stockage : Postgres (tables et relations) + pgvector pour la recherche. Une base orientée graphe ne sera envisagée que si les requêtes l'exigent (ADR à ce moment).
- Les modèles canoniques actuels (`shared_kernel`) deviennent les premiers types d'entités.

## 3. Mémoire de l'organisation
- Ce qui est enregistré : corrections de champs, approbations et refus avec leur motif, réécritures de relances, réponses validées.
- Usage : exemples fournis aux agents (par fournisseur, par compte, par type de demande) et **règles proposées** à un administrateur (« ce fournisseur facture toujours sur le compte 6063 ») ; une règle n'est jamais appliquée sans validation.
- Garde-fous : cloisonnée par UO ; données personnelles minimisées ; effaçable (droit à l'effacement) ; chaque usage de la mémoire est cité dans la décision de l'agent ; une mémoire qui dégrade les évaluations est désactivée (D).
- Premier usage : **mémoire fournisseur** dans le produit A (S16 à S18).

## 4. Garde-fous par action et agents déclarés
- Matrice déclarée dans le pack : pour chaque agent, chaque action (lire, écrire, envoyer à l'externe, supprimer…) et chaque UO, la valeur **autorisé**, **approbation** ou **bloqué**. Fusion : le plus restrictif l'emporte (règles de sécurité existantes).
- Un agent est une déclaration : description, sources, objets, outils, garde-fous, canaux, routines, modèle et budget. Ajouter un agent ne demande pas de code.
- Création par description (F2) : le LLM propose la déclaration, un administrateur la valide, les évaluations passent avant activation.
- La console (D, S23) affiche la matrice effective de chaque UO.

## 5. Canaux et routines
- Canaux : web, email, Teams, Slack ; puis Telegram et WhatsApp Business. L'identité d'un canal est rattachée à l'annuaire ; une action sensible demande une confirmation dans l'interface web.
- Routines : tâches planifiées (cron Arq) déclarées dans le pack, par UO et dans son fuseau horaire, avec budget ; exemples : relève des sources (A), point du matin (F), rapport d'hygiène CRM (E), synthèse des factures en attente (A).

## 6. Catalogue d'intégrations
- Catégories ajoutées à [01](01-socle-commun.md) §3.5 : `CRM`, `Calendar`, `MeetingTranscript`, `Chat`, `ProjectTool`, `Storage`, `Finance`.
- Priorités : CRM (HubSpot, Salesforce, Pipedrive, Odoo CRM) ; Microsoft 365 et Google Workspace (mail, agenda, fichiers) ; Teams et Slack ; transcription (Fireflies, Gong et un import générique) ; projets (Jira, Linear, Notion) ; finance (Stripe, Pennylane, Xero, QuickBooks).
- **Largeur sans tout coder** : webhooks sortants signés (« facture validée », « opportunité à risque », « tâche créée ») et entrants, utilisables depuis n8n, Make ou Zapier ; client MCP pour consommer des outils externes dans les garde-fous.
- Catalogue visible dans la console : connecteurs installés, capacités (`read`, `write`, capacités métier), UO qui les utilisent, santé.
- Chaque connecteur garde sa **suite de contrat** ; les écritures restent explicitement autorisées.

## 7. Serveur MCP unifié
- Un seul serveur MCP expose les produits (factures, pipeline, tâches, connaissances, requêtes) avec **les droits de l'utilisateur** (OAuth 2.1 via Keycloak), jamais un jeton global.
- Les outils exposés suivent les garde-fous : une écriture soumise à approbation crée une approbation dans F au lieu d'agir.
- Démarre avec S20 (produit A), étendu à chaque nouveau produit.
