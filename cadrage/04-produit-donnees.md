# 04 — Produit B. Données

> Regroupe les anciens modules Copilote données et Reporting de gestion (archivés dans [archive/](archive/)). **Deuxième produit construit.**

## 1. Problème et valeur
Les équipes métier attendent des jours une réponse chiffrée ; les contrôleurs de gestion de chaque BU passent des jours à produire des rapports mensuels avec des définitions d'indicateurs qui divergent d'une BU à l'autre.

**Valeur :** des chiffres justes, sourcés et cohérents entre BU, accessibles en langage naturel et dans des rapports automatiques, sans contourner la gouvernance des données.

## 2. Mécanique commune : la couche sémantique
Une seule **couche sémantique** décrit les données : tables et colonnes, glossaire métier, indicateurs définis une fois (ex. « CA net = factures − avoirs, hors inter-sociétés »), jointures autorisées, colonnes interdites, exemples validés question → requête. Elle est définie au niveau groupe et surchargée par BU (mapping vers les sources de chaque BU).

```
Question ou rapport planifié → résolution du glossaire et des indicateurs → clarification si ambigu
→ génération SQL → validation (analyse avec sqlglot, liste blanche, droits du rôle et de l'UO)
→ exécution (compte en lecture seule, délai et limite) → contrôle de cohérence
→ synthèse + tableau + graphique + SQL affiché → audit
```

**Règle fixe : aucun chiffre n'est produit par le LLM.** Tous les chiffres viennent des requêtes ; le LLM rédige les questions SQL et les commentaires, vérifiés automatiquement contre les résultats.

## 3. Utilisateurs

| Persona | Besoin |
|---|---|
| Manager de BU | Comprendre ses chiffres sans attendre |
| Contrôleur de gestion BU / groupe | Rapports fiables, commentaires d'écarts, consolidation |
| Analyste data | Moins de demandes simples, garder la maîtrise des définitions |
| Responsable des données / DPO | Gouvernance, droits, audit |
| Direction | Rapport consolidé à temps |

## 4. Périmètre

### Extension 1 (copilote)
- Connexion Postgres / MySQL en lecture seule ; couche sémantique dans le pack.
- Validation SQL : une seule instruction `SELECT`, tables et colonnes autorisées, `LIMIT` imposé, délai maximum.
- Réponse : synthèse, tableau, graphique, **SQL affiché**, hypothèses explicites ; clarification en cas d'ambiguïté.
- Sécurité ligne et colonne selon le rôle **et l'UO**.

### Extension 2 (reporting)
- Rapports planifiés par BU et consolidé groupe : budget / réalisé / année précédente, conversion de devises au taux du groupe.
- Commentaires d'écarts pré-rédigés, chaque affirmation reliée au chiffre qui la justifie ; circuit de relecture par le contrôleur de la BU.
- Export dans les gabarits du groupe (PowerPoint, PDF, Excel) ; diffusion par rôle.

### Backlog
- Import d'une couche sémantique existante (dbt, Cube, modèles de BI) ; entrepôts (BigQuery, Snowflake, Databricks, SQL Server) ; alertes sur anomalies ; prévisions.

### Hors périmètre
- Toute écriture en base. Consolidation statutaire. Remplacement de l'outil de BI ou de consolidation.

## 5. Adaptation
Connexions par UO ; couche sémantique groupe + surcharges BU ; colonnes interdites ; filtres de lignes par rôle ; exercice fiscal, devises, langues ; gabarits et calendrier de clôture.

## 6. Sécurité

| Menace (STRIDE) | Exemple | Contrôle |
|---|---|---|
| Usurpation | Utilisateur qui se fait passer pour le contrôleur groupe | SSO, rôles portés par l'UO |
| Altération | Requête destructrice générée | Compte en lecture seule **et** validation sqlglot **et** liste blanche |
| Répudiation | Contestation d'un chiffre diffusé | Audit : question, SQL, résultat, versions |
| Divulgation | Salaires, marges d'une autre BU, réidentification | Colonnes interdites, filtres par UO, agrégation sous un seuil d'effectif |
| Déni de service | Requête très coûteuse | Délai, limite, réplica de lecture recommandé |
| Élévation de privilège | Contournement du filtre par une jointure | Validation sur l'arbre syntaxique complet, tests de contournement en CI |

## 7. Indicateurs (hypothèses à vérifier)

| Indicateur | Hypothèse cible |
|---|---|
| Exactitude du résultat sur le jeu de questions | ≥ 85 % |
| Requêtes dangereuses exécutées | 0 |
| Temps jusqu'à la réponse | < 15 s |
| Chiffres des rapports identiques à la source | 100 % |
| Commentaires d'écarts acceptés avec modifications mineures | ≥ 60 % |

## 8. Critères d'acceptation
- Base du groupe fictif (au moins 30 tables, noms peu explicites, incohérences) + jeu public de text-to-SQL (BIRD ou Spider) pour comparer.
- Un manager de BU et le contrôleur groupe obtiennent des périmètres différents pour la même question.
- Suite de requêtes destructrices et de contournement 100 % bloquée.
- Rapport consolidé des 3 BU fictives produit automatiquement (extension 2).

## 9. Compétences FDE développées
Modélisation sémantique, gouvernance des données, défense en profondeur, harmonisation d'indicateurs entre entités, dialogue avec des équipes data et des directions financières.
