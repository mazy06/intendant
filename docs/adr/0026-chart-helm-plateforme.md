# ADR-0026 — Un chart Helm pour les cinq services du noyau

**Statut** — Accepté

Le bloc 1e utilise Kubernetes en local et vise k3s pour la démo en ligne. L'installation de S24 doit rester rejouable sur k3d avec les mêmes images Intendant que Docker Compose.

Nous livrons un chart sans dépendances Helm externes pour l'API, le web, Keycloak, Postgres avec pgvector et Redis. Ces composants utilisent des services privés au cluster. Le web relaie l'API et le parcours OIDC sous une seule origine. Helm fixe l'origine du realm et fournit la configuration publique Angular au démarrage du navigateur. Docker Compose monte la même définition du realm et conserve sa configuration locale. [Configuration du proxy Keycloak](https://www.keycloak.org/server/reverseproxy)

Les cinq déploiements utilisent une instance chacun. Le volume de l'API conserve les données du pack, l'audit et les pauses S23. Postgres conserve les bases de la plateforme et de Keycloak sur un second volume avec des rôles séparés. Redis sert de cache et de file éphémère pour ce périmètre. Kubernetes fournit les identifiants depuis un Secret préexistant. Le chart ne demande aucun accès à l'API Kubernetes pour les applications.

Les racines des conteneurs sont en lecture seule. Les écritures sont limitées aux volumes d'état et aux répertoires temporaires montés. Un conteneur d'initialisation prépare une distribution Keycloak optimisée sur volume temporaire, montée ensuite en lecture seule. La CI installe les mêmes manifests dans un namespace qui applique le profil `restricted` et vérifie aussi la connexion OIDC derrière nginx.

Ce choix vise une installation mono-instance et un parcours de démo reproductible. La mise en service publique, la publication des images cloud, le stockage géré et la haute disponibilité feront l'objet des tranches suivantes.
