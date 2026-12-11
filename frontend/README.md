# Interface Intendant

Angular 22 et Angular Material. Connexion OIDC (flux « authorization code » + PKCE) et client HTTP généré depuis le contrat de l'API ([ADR-0010](../docs/adr/0010-oidc-keycloak-et-interface-angular.md)).

```bash
nvm use                 # Node de .nvmrc
npm ci
npm start               # http://localhost:4200, API relayée vers localhost:8000
```

Le développement suppose Keycloak et l'API lancés (`docker compose up keycloak api` à la racine).

- `src/app/api/` : client généré, à ne pas modifier. Régénérer après tout changement de l'API : `make api-client` à la racine.
- `src/app/auth/` : configuration OIDC et stockage des jetons (en mémoire seulement).
- `src/app/configuration/` : écran de la configuration effective d'une UO.

Contrôles : `make check-front` à la racine (client à jour, lint, tests avec couverture, build, audit).
