# Interface Intendant

Angular 22 et Angular Material. Le [système de design Intendant](DESIGN.md) décrit le thème et les composants partagés. Connexion OIDC (flux « authorization code » + PKCE) et client HTTP généré depuis le contrat de l'API ([ADR-0010](../docs/adr/0010-oidc-keycloak-et-interface-angular.md)).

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

## Tests navigateur

Les tests Playwright couvrent la fiche du gabarit en vue large et étroite, les déplacements au clavier et la fermeture des menus, sélecteurs et modales. Ils passent par la connexion Keycloak de la démonstration et la galerie authentifiée.

Le workflow [Qualité](../.github/workflows/qualite.yml) exécute la suite dans Chromium à chaque pull request, avec une instance Docker et un compte de démonstration propres au job.

Avec l’interface Docker active sur le port 4200 et les dépendances frontend installées, exécuter depuis la racine :

```bash
npm --prefix frontend exec -- playwright install chromium
INTENDANT_E2E_PASSWORD="$(docker compose exec -T keycloak /bin/bash -c '. /run/demo/intendant-admin.env && printf "%s" "$INTENDANT_LOCAL_ADMIN_PASSWORD"')" npm --prefix frontend run test:e2e
```

Le compte utilisé par défaut est `admin@intendant.test`. Pour un autre compte de démonstration, renseigner `INTENDANT_E2E_USER` et `INTENDANT_E2E_PASSWORD`. La suite ouvre une session isolée par test.
