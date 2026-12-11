# ADR-0009 — API FastAPI et démonstration `docker compose`

- **Statut :** accepté
- **Date :** 2026-12-10
- **Contexte(s) métier concerné(s) :** `socle` (santé), `organisation`, racine de composition

## Contexte
Le cadrage veut une démonstration en une commande (`docker compose up`) et une interface Angular générée depuis l'OpenAPI de FastAPI (D5). Langfuse v4 auto-hébergé (D17) compte six conteneurs (web, worker, ClickHouse, MinIO, Redis, Postgres), environ 3 Go de mémoire et cinq secrets. L'authentification n'arrive qu'avec S8.

## Options étudiées
| Option | Pour | Contre |
|---|---|---|
| **Socle par défaut, Langfuse dans un profil** | `docker compose up` démarre en moins d'une minute ; Langfuse à la demande | Deux commandes à documenter |
| Tout par défaut | Une seule commande pour tout | Lourd pour qui veut seulement voir l'API |
| Secrets de démonstration écrits dans `compose.yaml` | Simple | Mots de passe dans le dépôt, signalés par l'analyse de secrets |

## Décision
- **API** : FastAPI, confiné aux `entrypoints` et à la racine de composition (contrat d'architecture). Routes `/health/live` (vivacité, sans dépendance), `/health` (prête : pack, et Postgres, Redis, Langfuse quand ils sont déclarés ; 503 sinon, sans adresse ni message d'erreur) et `/v1/configuration-effective?uo=…` (références de secrets masquées : ni valeur ni emplacement).
- **Contrat versionné** : préfixe `/v1`, version `1.0.0`, contrat publié dans `docs/api/openapi.json` (`make openapi`) ; un test échoue si l'API s'en écarte. Le client Angular sera généré depuis ce fichier.
- **Santé** : sous-contexte `socle.sante` (rapport, sondes derrière un port). Sondes en temps borné (2 s), qui ne lèvent jamais ; Redis interrogé en protocole texte, sans client supplémentaire ; adresse mal formée refusée au démarrage.
- **Image** : lance l'API par défaut (`intendant serve --host 0.0.0.0`), contrôle de santé intégré ; toute commande de la CLI reste disponible.
- **Compose** : `docker compose up` démarre l'API, Postgres 17 + pgvector et Redis ; `--profile langfuse` ajoute Langfuse, qui reçoit les traces OpenTelemetry de l'API. Postgres et Redis n'ont aucun port publié et pas de mot de passe ; l'API et Langfuse ne sont publiés que sur l'hôte local. Les secrets de Langfuse sont générés au premier lancement par un conteneur d'initialisation : un fichier par service, propriété de ce seul service, droits 0400, jamais dans le dépôt.
- Images épinglées par empreinte.

## Conséquences
- Positives : démonstration en une commande, vérifiée de bout en bout (traitement persisté dans Postgres, traces visibles dans Langfuse) ; contrat d'API figé et testé.
- Négatives : API sans authentification jusqu'à S8 (publiée sur l'hôte local seulement) ; les commandes lancées par `docker compose exec api intendant …` n'exportent pas leurs traces vers Langfuse, seul le processus de l'API le fait ; mises à jour des empreintes d'images à faire à la main (Dependabot retiré).

## Revue
S8 : authentification OIDC de l'API, CORS pour l'interface. Bloc 1e : chart Helm et secrets du coffre au lieu du conteneur d'initialisation.
