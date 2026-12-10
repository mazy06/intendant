# ADR-0001 — Monolithe modulaire, hexagonal par contexte métier

- **Statut :** accepté
- **Date :** 2026-12-10
- **Contexte(s) métier concerné(s) :** tous

## Contexte
Un seul développeur, environ 10 h par semaine, 4 produits et un socle qui doivent se décliner chez plusieurs clients et BU sans modifier le cœur. Les connecteurs (ERP, ticketing, GED, LLM) varient d'un client à l'autre ; les règles métier non.

## Options étudiées
| Option | Pour | Contre |
|---|---|---|
| Microservices par produit | Déploiement indépendant | Coût d'exploitation hors de portée, transactions distribuées, démo complexe |
| Monolithe sans frontières | Rapide au début | Produits indissociables, impossible d'activer un produit par BU, tests lents |
| **Monolithe modulaire, hexagonal par contexte** | Un seul déploiement, frontières vérifiées, adaptateurs interchangeables | Discipline d'architecture à outiller |

## Décision
- Un paquet Python `plateforme`, un sous-paquet par contexte métier (`organisation`, `documents`, `donnees`, `connaissances`, `gouvernance`), plus `shared_kernel`, `socle` et `bootstrap`.
- Dans chaque contexte : `domain` (Python pur) ← `application` (cas d'usage, ports en `Protocol`) ← `infrastructure` (adaptateurs) et `entrypoints` (API, CLI). Câblage uniquement dans `bootstrap`.
- Un contexte n'importe un autre contexte que par son module `public`.

## Conséquences
- Positives : adaptateurs remplaçables par client, domaine testable en millisecondes, découpage en services possible plus tard le long des contextes.
- Négatives et dette acceptée : un peu de code de traduction entre couches.
- Règles vérifiées : `.importlinter` et `tests/architecture/test_architecture.py`.

## Revue
Si un produit doit être déployé ou mis à l'échelle séparément chez un client.
