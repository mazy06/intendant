# ADR-0016 — Ingestion des documents : sources du pack, stockage objet, file Arq

- **Statut :** accepté
- **Date :** 2026-12-11
- **Contexte(s) métier concerné(s) :** `documents`, `organisation`, `socle.orchestration`

## Contexte
Le produit A commence par la prise en charge des documents reçus : factures déposées dans un dossier ou reçues par email (S14, [#28](https://github.com/mazy06/morphic-ai/issues/28)). Chaque UO a ses sources ; le groupe borne la taille, les pages et le débit ; un document ne doit être traité qu'une fois et jamais perdu. Le cadrage retient Redis et Arq pour la file, et un stockage objet pour les documents.

## Options étudiées
| Sujet | Option retenue | Écartée | Raison |
|---|---|---|---|
| Déclaration des sources | Sous `products.documents.sources.<nom>` dans le pack | Fichier propre aux connecteurs | Fusion, schéma, origine et secrets par référence (S1, S2) déjà disponibles |
| Relève | Déclenchée (`intendant documents ingest`, cron, ordonnanceur) | Boucle permanente, inotify, IMAP IDLE | Simple à exploiter et à tester ; le domaine ne change pas si une boucle s'ajoute |
| Type du document | Signature du contenu (premiers octets) | Extension, type MIME annoncé | Un expéditeur contrôle l'extension et l'en-tête |
| Pages d'un PDF | pdfium, ouverture sans rendu | Rendu, ou aucune borne | Borne le coût de l'extraction (S16) sans interpréter le contenu |
| Doublons | Empreinte SHA-256 réservée dans l'UO, atomique (`SET NX`, `INSERT OR IGNORE`) | Nom de fichier, message-ID | Même contenu, même document, quelle que soit la source |
| Quotas | Fenêtre d'une heure UTC, compteur par source et par UO, réservés ensemble (script Lua, transaction SQLite) | Seau à jetons | Lisible par un administrateur ; deux relèves simultanées ne dépassent pas le quota |
| Au-delà du quota | Le document reste dans sa source | Refus, ou file d'attente illimitée | Rien n'est perdu ; la source sert de tampon ; l'alerte prévient |
| Stockage | Port `DocumentStore` : MinIO (S3) en démonstration et production, disque pour la CLI | Base de données | Volume et coût ; clé `<UO>/<empreinte>` cloisonnée par UO |
| File | Arq sur Redis, identifiant de tâche = UO et empreinte ; file locale sans Redis | Celery, RQ | Choix du cadrage ; asynchrone ; mise en file idempotente |
| Traitement | Graphe générique du socle « enregistrer, puis attendre », nommé `document_recu` par la racine de composition | Graphe propre au produit dans `documents` | Le socle reste ignorant des produits ; S16 remplacera l'attente par l'extraction |

## Décision
- La relève lit chaque source de l'UO, contrôle chaque fichier avant tout stockage (taille annoncée, type au contenu, taille minimale utile pour une image — voir ADR-0017 —, pages), réserve son empreinte puis son quota, le stocke, le met en file, et seulement ensuite le classe dans sa source : `traites/`, `refuses/`, `ignores/` pour un dossier ; message marqué lu (et `intendant-refuse` s'il contient un refus) pour une boîte IMAP, à condition que toutes ses pièces jointes aient une issue. Un échec du stockage ou de la file libère l'empreinte et laisse le fichier en place.
- Une source injoignable n'arrête pas les autres ; la commande sort en code 1.
- L'audit nomme la source, l'UO et l'empreinte (`resource = <source>/<empreinte>`) et la raison d'un refus, jamais le contenu, le nom du fichier ni l'expéditeur. L'expéditeur d'un email suit le document jusqu'au traitement (pour S17), pas dans les journaux.
- Moindre privilège : `ResolveRuntimeConfiguration` accepte un périmètre ; l'ingestion ne résout que les secrets de `products.documents.sources`. Le mot de passe d'une boîte est obligatoirement une référence de secret (schéma), et la connexion IMAP est toujours chiffrée.
- Une boîte IMAP (serveur, compte, secret) ne se déclare que dans le pack du groupe : sinon une surcharge de BU pourrait envoyer à son propre serveur le mot de passe de la boîte d'une autre UO. Une UO ne déclare qu'un dossier relatif, sous `depot/<UO>/`. La règle est vérifiée par `pack validate` et de nouveau à chaque relève.
- Un fichier est ouvert une seule fois, sans suivre de lien, et lu au plus jusqu'à la borne plus un octet ; les tâches Arq sont sérialisées en JSON, pas en pickle.
- Limites du groupe en `plafond` : `ingestion.max_size_mb` (20), `ingestion.max_pages` (50), `ingestion.quota_per_hour` (200 par UO), `sources.*.quota_per_hour` (100 par source).
- Démonstration : profil compose `documents` (MinIO dédié aux documents, worker, GreenMail pour la suite de contrat IMAP).

## Conséquences
- Positives : une source s'ajoute dans le pack sans code ; chaque document admis a un traitement `document_recu` persistant (Postgres), repris par S16.
- Négatives : la relève doit être planifiée par l'exploitant ; un fichier plus gros que la borne n'est pas chargé, mais un message IMAP jusqu'à deux fois la borne l'est, pour en lire les pièces jointes. Le Redis de la démonstration n'a pas d'authentification (réseau interne de compose) ; en production, Redis doit en exiger une.
