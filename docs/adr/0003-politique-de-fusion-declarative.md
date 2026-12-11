# ADR-0003 — Règles de fusion de la configuration déclarées, pas codées

- **Statut :** accepté
- **Date :** 2026-12-10
- **Contexte(s) métier concerné(s) :** `organisation`

## Contexte
La configuration effective d'une UO fusionne le groupe et ses surcharges. Pour la sécurité, « le plus restrictif l'emporte » ([11](../../cadrage/11-organisation-multi-bu.md) section 3.2) : mais « restrictif » dépend du paramètre (un plafond plus petit, un seuil plus grand, une liste de masquage plus longue). Chaque produit ajoute ses paramètres.

## Options étudiées
| Option | Pour | Contre |
|---|---|---|
| Règles codées par paramètre (`if path == ...`) | Simple au début | Chaque nouveau paramètre modifie le socle ; contraire au principe « cœur stable » |
| **Politique de fusion déclarée** : chemin → stratégie | Un produit ajoute ses paramètres sans toucher au socle ; politique lisible et testable | Une politique à tenir à jour |

## Décision
Une politique versionnée (`src/intendant/organisation/infrastructure/data/merge_policy.yaml`) associe un chemin de paramètre à une stratégie parmi un ensemble fermé : `plus_bas_l_emporte` (défaut), `liste_ajout`, `plafond`, `plancher`, `ensemble_croissant`, `budget`. Le domaine implémente les stratégies ; la politique est une donnée. Une surcharge qui assouplit une stratégie de sécurité ou modifie un chemin verrouillé rend le pack invalide.

## Conséquences
- Positives : un nouveau paramètre de sécurité = une ligne de politique et un test.
- Négatives : un paramètre de sécurité oublié dans la politique serait fusionné en `plus_bas_l_emporte`. Parade : revue de la politique dans la DoD de chaque story qui ajoute un paramètre ; depuis S2, le JSON Schema porte la règle de fusion de chaque paramètre (`x-intendant-fusion`) et un test vérifie sa cohérence avec la politique.

## Revue
Si une stratégie nécessite une logique non exprimable par les six stratégies.
