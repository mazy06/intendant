# ADR-0018 — Renommage du projet en Intendant

- **Statut :** accepté
- **Date :** 2026-12-11
- **Contexte(s) métier concerné(s) :** tous

## Contexte
Le projet s'appelait Morphic. Une société du même secteur exploite ce nom (morphic.io, « IA souveraine », plateforme d'agents pour l'entreprise) : risque de marque, confusion des prospects, référencement impossible. Il faut renommer avant la démo publique et les articles (S25 à S27). Analyse : [comparaison avec morphic.io](../analyses/2026-12-11-comparaison-morphic-io.md).

## Options étudiées
| Nom | Retenu | Raison |
|---|---|---|
| **Intendant** | oui | Celui qui gère les affaires de la maison pour le compte de son maître et lui rend des comptes : des agents qui agissent pour l'entreprise, dans un cadre, avec audit. Compris en anglais et en allemand ; commande courte |
| Escouade, Escient, Greffier | non | Connotation militaire, mot rare, ou trop centré sur le produit A |
| Trame | non | Déjà porté par Trame Labs, startup française d'IA pour la finance |

## Décision
- Tout devient `intendant` : paquet Python `intendant` et projet `intendant`, commande `intendant`, variables `INTENDANT_*`, attributs OpenTelemetry `intendant.*`, mot-clé de schéma `x-intendant-fusion`, état local `.intendant/`, royaume Keycloak `intendant`, base et rôle Postgres `intendant`, module Odoo `intendant_brouillons`, mot-clé IMAP `intendant-refuse`, compartiment S3 `intendant-documents`, services et images Compose.
- Aucune compatibilité avec les anciens noms : il n'existe ni client ni donnée réelle. Le journal d'audit chaîné garde ses entrées passées telles qu'écrites.
- Le dépôt GitHub (`mazy06/morphic-ai`) et le projet SonarCloud (`mazy06_morphic-ai`) gardent leur nom jusqu'à leur renommage, fait à part ; les liens vers les issues restent valides (redirection GitHub).

## Conséquences
- Une démo Compose existante doit être recréée : `docker compose down -v`, puis `deploy/compose/secrets.sh` pour régénérer les secrets sous les nouveaux noms de variables.
- Avant tout usage commercial : recherche d'antériorité INPI, EUIPO et WIPO en classes 9 et 42, domaines et organisation GitHub.
