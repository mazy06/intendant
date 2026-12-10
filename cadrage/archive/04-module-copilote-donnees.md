# 04 — Module Copilote données (text-to-SQL)

## 1. Problème et valeur
Les équipes métier attendent des jours une réponse chiffrée des équipes data, qui passent une grande partie de leur temps sur des demandes simples et répétitives.

**Valeur :** des réponses en langage naturel, sourcées et vérifiables, en quelques secondes, sans contourner la gouvernance des données.

## 2. Utilisateurs

| Persona | Besoin | Interaction |
|---|---|---|
| Manager métier | « Pourquoi le CA baisse en mars dans le Sud ? » | Pose des questions, lit tableaux et graphiques |
| Analyste data | Garder le contrôle, réduire les demandes simples | Maintient la couche sémantique, valide les requêtes de référence |
| Responsable des données | Gouvernance, conformité | Définit les colonnes interdites, les rôles, consulte l'audit |

## 3. Périmètre fonctionnel

### MVP
- Connexion à une base (Postgres, MySQL) avec un **compte en lecture seule**.
- **Couche sémantique** dans le pack : description des tables et colonnes, glossaire métier, indicateurs définis (ex. « CA net = somme des factures − avoirs »), jointures autorisées, exemples question → requête validés.
- Génération SQL, **validation par analyseur** (une seule instruction `SELECT`, tables et colonnes en liste blanche, `LIMIT` imposé, délai d'exécution maximum).
- Réponse : texte de synthèse, tableau, graphique automatique, **requête SQL affichée** et hypothèses explicites.
- Demande de clarification quand la question est ambiguë (« par CA, entends-tu HT ou TTC ? »).
- Contrôle d'accès : sécurité au niveau ligne et colonne selon le rôle.

### V1
- Analyses en plusieurs étapes (décomposition d'une baisse par région, produit, canal).
- Questions favorites et rapports planifiés envoyés dans Teams ou Slack.
- Retour utilisateur (« réponse fausse ») qui alimente le jeu d'évaluation.
- Connecteurs entrepôts : BigQuery, Snowflake, SQL Server.

### V2
- Import automatique d'une couche sémantique existante (dbt, Cube, modèles de BI).
- Alertes sur anomalies.

### Hors périmètre
- Toute écriture en base. Toute requête sur des tables non déclarées.

## 4. Flux principal
```
Question → résolution du glossaire et des indicateurs → clarification si ambigu
→ génération SQL → validation (analyseur, liste blanche, droits du rôle) → exécution (lecture seule, délai, limite)
→ contrôle de cohérence du résultat → synthèse + tableau + graphique + SQL affiché → audit
```

## 5. Points d'adaptation (pack client)
- Connexion et schéma ; dossier `semantic/` (tables, colonnes, glossaire, indicateurs, exemples).
- Colonnes interdites ou masquées, filtres de lignes par rôle.
- Langue, format des nombres et des dates, exercice fiscal.

## 6. Sécurité spécifique
- Défense en profondeur : compte en lecture seule **et** analyseur SQL **et** liste blanche ; aucune de ces barrières ne suffit seule.
- Requêtes coûteuses bornées (délai, nombre de lignes, réplica de lecture recommandé).
- Données personnelles : agrégation imposée en dessous d'un seuil d'effectif pour éviter la réidentification (option).
- Résultats renvoyés au LLM pour synthèse : seulement un échantillon ou des agrégats, configurable.

## 7. Indicateurs et ROI
| Indicateur | Cible MVP |
|---|---|
| Exactitude du résultat sur jeu de référence (résultat identique à la requête validée) | ≥ 85 % |
| Requêtes dangereuses exécutées | 0 |
| Temps moyen jusqu'à la réponse | < 15 s |
| Demandes simples évitées pour l'équipe data | à mesurer en pilote |

## 8. Critères d'acceptation MVP
- Base de démonstration réaliste : au moins 30 tables, noms peu explicites, données incohérentes.
- Jeu de référence d'au moins 80 questions avec réponses attendues.
- Deux rôles qui obtiennent des résultats différents pour la même question.
- Suite de tests SQL destructeurs et d'injection 100 % bloquée.

## 9. Compétences FDE développées
Modélisation sémantique, gouvernance des données, sécurité défense en profondeur, MCP, dialogue avec une équipe data souvent sceptique.
