# ADR-0005 — Annuaire importé par une couche anti-corruption, conservé en instantané local

- **Statut :** accepté
- **Date :** 2026-12-10
- **Contexte(s) métier concerné(s) :** `organisation`

## Contexte
Les UO et les utilisateurs viennent de l'annuaire du client (Entra ID, Okta, Keycloak…), exporté en SCIM 2.0. Cet export est une entrée non fiable, volumineuse et chargée de données personnelles. Le pack, lui, est versionné et validé en CI. Aucune base de données n'existe encore (elle arrive avec l'audit, S4).

## Options étudiées
| Option | Pour | Contre |
|---|---|---|
| Lire l'export à chaque commande | Rien à stocker | Export lent à relire ; pas de rejeu idempotent ; données personnelles à manipuler partout |
| Annuaire versionné dans le pack | Revue en PR | Données personnelles dans Git : exclu |
| **Couche anti-corruption + instantané local** (`<pack>/.intendant/annuaire.json`) | Domaine minimal (`id`, `userName`, UO) ; import atomique et idempotent ; port `DirectoryRepository` remplaçable par une base | Un fichier d'état à protéger hors Git |

## Décision
Le port `DirectorySource` lit l'export SCIM et n'en garde que `id`, `userName`, `active` et les appartenances. Le domaine construit l'annuaire (UO du mapping et leurs ancêtres, rattachement déterministe) ou refuse l'export en listant toutes les incohérences. Le port `DirectoryRepository` conserve le dernier annuaire : instantané JSON trié (octets identiques d'un import à l'autre), écrit dans un fichier temporaire puis renommé, droits 0600, dossier exclu de Git par son propre `.gitignore`.

## Conséquences
- Positives : `pack validate` et `pack resolve` connaissent les UO réelles ; un import raté ne laisse aucun état intermédiaire ; la CI reste sans données personnelles.
- Négatives : la cohérence UO / surcharges n'est vérifiée que là où l'annuaire est importé. Les groupes imbriqués ne sont pas dépliés.

## Revue
Arrivée de la base de données (S4) : l'instantané devient une table, le port ne change pas. Synchronisation SCIM en temps réel (push).
