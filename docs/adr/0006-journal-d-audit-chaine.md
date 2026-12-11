# ADR-0006 — Journal d'audit chaîné par hash, traces OpenTelemetry par ports

- **Statut :** accepté
- **Date :** 2026-12-10
- **Contexte(s) métier concerné(s) :** `socle` (audit, observabilité), `organisation`

## Contexte
Le cadrage exige un journal d'audit en ajout seul, chaîné par hash, exportable vers le SIEM du client, qu'on ne peut pas désactiver depuis l'application ; et des traces OpenTelemetry de bout en bout, sans contenu sensible. La base de données n'arrive qu'avec S7 (`docker compose`). Les contextes métier ne doivent dépendre ni du socle technique ni d'OpenTelemetry.

## Options étudiées
| Option | Pour | Contre |
|---|---|---|
| Logs applicatifs signés | Simple | Pas de détection de suppression ni d'insertion |
| Table Postgres dès maintenant | Transactions, requêtes | Base absente avant S7 |
| **Fichier JSON Lines chaîné par hash**, verrou exclusif, derrière un port `AuditLog` | Vérifiable avec un simple outil ; format directement ingérable par un SIEM ; port remplaçable par une table | Troncature et réécriture complète détectables seulement avec une tête notée ailleurs |
| Appeler OpenTelemetry dans les cas d'usage | Moins de code | Couple le métier à une bibliothèque d'infrastructure |

## Décision
- `socle.audit` est un sous-contexte hexagonal générique : un domaine pur (événement, chaînage SHA-256 sur une forme canonique, vérification en un passage), un port `AuditLog` (ajout atomique, lecture en flux), un adaptateur JSON Lines (`flock`, `O_APPEND`, `fsync`, 0600, `.gitignore`), la commande `intendant audit verify [--ancre]`.
- Le domaine n'accepte que des identifiants techniques et des compteurs : une donnée personnelle ou un texte libre ne peut pas entrer dans le journal.
- Le contexte `organisation` déclare deux ports, `AuditTrail` et `Tracer` ; la racine de composition les branche sur `socle.audit` (avec l'acteur et le produit) et sur `socle.observabilite` (OpenTelemetry). Un contrat d'architecture interdit `opentelemetry` dans les contextes métier et tout contexte métier dans le socle.
- L'audit n'a pas d'interrupteur : un journal indisponible fait échouer l'action, et les secrets ou les membres ne sont rendus qu'après l'écriture de l'événement.

## Conséquences
- Positives : altération détectable par `audit verify` ; fichier exportable tel quel vers un SIEM ; métier testable avec des faux ; export OTLP par les variables standard.
- Négatives : un import d'annuaire est enregistré avant son événement d'audit ; si le journal échoue à ce moment, l'annuaire est à jour sans trace (à fermer avec une transaction commune quand le journal sera en base). Une tête doit être notée hors du journal pour détecter une troncature.

## Revue
Arrivée de Postgres (S7) : `AuditLog` en table, insertion dans la transaction de l'action. Export SIEM (syslog) et stockage WORM (produit D).
