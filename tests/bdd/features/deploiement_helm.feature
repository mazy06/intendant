# language: fr
Fonctionnalité: Déployer la plateforme Intendant depuis le même chart Helm

  Scénario: Les cinq services sont prêts à être installés
    Quand le chart est rendu avec les valeurs k3d
    Alors le chart déclare l'API, le web, Keycloak, Postgres avec pgvector et Redis
    Et chaque conteneur s'exécute sans privilège avec des ressources et des sondes

  Scénario: Les environnements utilisent leurs propres références
    Quand le chart est rendu avec une origine HTTPS et un nom de secret client
    Alors Keycloak et l'interface utilisent l'origine publique du client
    Et les identifiants sont lus dans le secret Kubernetes désigné

  Scénario: Le déploiement k3d répond derrière l'interface
    Étant donné Intendant installé dans le cluster k3d de test
    Alors l'interface et l'état de santé complet répondent
    Et l'API refuse une demande métier sans jeton
    Et la découverte OIDC et la demande de connexion PKCE fonctionnent sur la même origine
