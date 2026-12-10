# ADR-0004 — Secrets passés par référence et résolus à l'exécution

- **Statut :** accepté
- **Date :** 2026-12-10
- **Contexte(s) métier concerné(s) :** `organisation` (puis tous les connecteurs)

## Contexte
Un pack client est versionné, relu en PR et validé en CI. Il doit pourtant désigner des adresses d'ERP, des identifiants et des clés d'API par entité. Un secret écrit dans le pack fuirait par l'historique Git, les journaux de CI et l'affichage de `pack resolve`.

## Options étudiées
| Option | Pour | Contre |
|---|---|---|
| Valeurs en clair, pack chiffré (SOPS) | Un seul fichier | Clé de déchiffrement à distribuer ; la valeur reste manipulable en clair partout |
| Interpolation `${VAR}` au chargement | Simple | Valeur en clair dès le chargement ; aucune frontière de type ; une faute de frappe donne une chaîne vide silencieuse |
| **Références typées résolues à l'exécution** (`env://NOM`, `vault://<montage>/<chemin>#<clé>`) | Le pack ne contient que des adresses ; la CI valide sans secrets ; la valeur résolue est un type masqué | Un port et des adaptateurs à maintenir |

## Décision
Une valeur texte qui commence par `env://` ou `vault://` est une référence de secret. Le domaine la valide (format strict, une faute de frappe rend le pack invalide). Le cas d'usage `ResolveRuntimeConfiguration` la résout par le port `SecretResolver` (variables d'environnement, Vault KV v2) et l'enveloppe dans `SecretValue`, dont toute représentation textuelle est `***` ; seul `reveal()` donne la valeur, au connecteur qui en a besoin. `pack validate` ne contacte aucun coffre.

## Conséquences
- Positives : aucun secret dans le dépôt ni dans les sorties ; les erreurs citent la référence, jamais la valeur ni la réponse du coffre ; un nouveau coffre = un adaptateur et la suite de contrat.
- Négatives : les références dans des listes ne sont pas reconnues (hypothèse de S2) ; la présence des secrets ne se vérifie qu'à l'exécution ou avec `pack resolve --secrets`.

## Revue
Ajout d'un coffre géré (AWS Secrets Manager, bloc 1e) ou besoin de rotation à chaud.
