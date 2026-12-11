# ADR-0010 — Authentification OIDC (Keycloak), périmètre de lecture et interface Angular

- **Statut :** accepté
- **Date :** 2026-12-10
- **Contexte(s) métier concerné(s) :** `socle.identite` (nouveau), `organisation`, racine de composition, `frontend`

## Contexte
Les routes métier de l'API (S7) étaient ouvertes sur l'hôte local. Le cadrage demande une connexion OIDC avec PKCE, sans jeton dans `localStorage`, et une interface Angular dont le client HTTP est généré depuis le contrat OpenAPI. Un utilisateur ne doit lire que la configuration des UO qui le concernent. Choix validés le 2026-12-10 : Keycloak dans `docker compose up` ; périmètre = UO de rattachement et descendantes, d'après l'annuaire importé (S3).

## Options étudiées
| Option | Pour | Contre |
|---|---|---|
| **Keycloak dans la démonstration** | Fournisseur OIDC standard, royaume importé au démarrage, aucun compte externe | Un conteneur de plus (~500 Mo) |
| Fournisseur externe (Entra ID, Auth0) | Proche de la production | Compte et configuration manuelle pour lancer la démo |
| Faux fournisseur maison | Léger | Ne prouve rien sur un vrai flux PKCE |
| **Jetons en mémoire** | Hors de portée d'un script qui lirait le stockage | Rechargement = passage silencieux par le fournisseur |
| Jetons en `sessionStorage` | Survit au rechargement | Lisible par tout script injecté |
| BFF (cookie de session côté serveur) | Aucun jeton dans le navigateur | Un service de plus ; reporté à l'industrialisation |

## Décision
- **Vérification des jetons** (`socle.identite`) : port `TokenVerifier`, adaptateur PyJWT confiné à ce sous-contexte (contrat d'architecture). RS256 ou ES256 seulement, émetteur, audience (`intendant-api`), expiration et `sub` obligatoires, 30 s de tolérance d'horloge, clés JWKS en cache 5 min, 2 s de délai. L'utilisateur est la revendication `email`, acceptée seulement si `email_verified` est vrai (un e-mail modifiable par son titulaire donnerait le périmètre d'un autre ; Keycloak repasse `email_verified` à faux à chaque changement) ; l'acteur du journal d'audit devient `oidc:<sub>`.
- **Fermé par défaut** : sans `INTENDANT_OIDC_ISSUER`, les routes `/v1` répondent 503 ; jeton absent ou invalide → 401 `WWW-Authenticate: Bearer` ; fournisseur injoignable → 503. Une adresse JWKS invalide empêche le démarrage.
- **Périmètre de lecture** (`organisation`) : un membre lit ses UO de rattachement et leurs descendantes (`Directory.readable_by`). Une UO hors périmètre et une UO inconnue reçoivent la même réponse 403 (pas d'énumération). Chaque refus est inscrit au journal d'audit (`configuration.read`, `refuse`) ; si le journal est indisponible, l'API répond 503 plutôt que de refuser sans trace. Les lectures accordées ne sont pas auditées (hypothèse de S7).
- **Valeurs verrouillées** : la configuration effective indique pour chaque paramètre s'il est verrouillé et par quel fichier.
- **Interface** (`frontend/`) : Angular 22, Material, `angular-oauth2-oidc` en flux « authorization code » + PKCE S256, client public `intendant-web`. Jetons en mémoire ; seules les valeurs à usage unique de la redirection (vérificateur PKCE, nonce) passent par `sessionStorage`, effacées au retour. Le jeton n'est joint qu'aux appels `/v1/`. Client HTTP généré par `ng-openapi-gen` depuis `docs/api/openapi.json` (`make api-client`), versionné, vérifié à jour par `make check-front`.
- **Démonstration** : nginx sans privilège sert l'interface et relaie l'API (même origine, pas de CORS), avec une politique de sécurité du contenu stricte (pas de script en ligne ni tiers, polices du système). Keycloak 26 importe le royaume `intendant` (comptes de l'annuaire de démonstration et un invité hors annuaire, inscription fermée, protection contre la force brute). Ses mots de passe sont générés au premier lancement par le conteneur de secrets commun à Keycloak et Langfuse. L'émetteur est `http://localhost:8080` (vu du navigateur), l'API lit les clés par le réseau interne. L'API importe l'annuaire de démonstration à chaque démarrage.

## Conséquences
- Toute nouvelle route `/v1` reçoit l'identité par dépendance FastAPI ; les cas d'usage décident des droits, pas l'interface.
- L'accueil affiche une action de connexion tant qu'aucun jeton valide n'est disponible. Après un rechargement, cette action reprend la session SSO Keycloak sans nouvelle saisie si elle est encore valide. Un BFF reste l'option si la politique de sécurité du client exige qu'aucun jeton n'atteigne le navigateur.
- HTTPS est exigé hors `localhost` ; la démonstration reste en HTTP local.
- `make check` exige Node (version dans `frontend/.nvmrc`).
