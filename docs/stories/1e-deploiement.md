# Bloc 1e — Déploiement

## S24 — Chart Helm Intendant

[Issue #38](https://github.com/mazy06/intendant/issues/38) · [ADR-0026](../adr/0026-chart-helm-plateforme.md)

| Cas BDD | Résultat attendu |
| --- | --- |
| Rendu du profil k3d | Le chart déclare cinq services, des conteneurs sans privilège et des sondes. |
| Rendu pour une autre origine | L'interface et Keycloak suivent l'origine choisie. Les identifiants sont référencés dans un Secret Kubernetes préexistant. |
| Installation sur k3d avec le profil de sécurité `restricted` | L'interface répond. L'API est saine, refuse les appels anonymes et autorise la consultation des périmètres français et allemand après connexion OIDC avec PKCE. |

### Rejouer le test k3d

Le test utilise Helm 3, k3d 5.8.3, `kubectl`, Docker et l'environnement Python du projet préparé avec `uv sync --frozen`. Le port local 4420 doit être libre. Il utilise un kubeconfig distinct et un namespace neuf.

```bash
docker build -t intendant:local .
docker build -t intendant-web:local frontend
k3d cluster create intendant-s24 --kubeconfig-update-default=false \
  --kubeconfig-switch-context=false --no-lb \
  --k3s-arg '--disable=traefik@server:*' --wait --timeout 120s
intendant_kubeconfig="$(mktemp)"
k3d kubeconfig get intendant-s24 > "$intendant_kubeconfig"
k3d image import intendant:local intendant-web:local -c intendant-s24
KUBECONFIG="$intendant_kubeconfig" scripts/test_helm_k3d.sh
```

Le script génère les identifiants du test, installe le chart et lance les scénarios BDD. Le transfert de port utilisé par le test est fermé à sa fin. Le workflow GitHub supprime son propre cluster éphémère. Le cluster créé par les commandes locales reste disponible pour inspection. Définir `INTENDANT_HELM_TEST_NAMESPACE` avec un nom neuf pour rejouer le test dans ce cluster.

Pour ouvrir l'interface, relancer `kubectl -n intendant-s24 port-forward svc/intendant-web 4420:8080` avec le même kubeconfig. Le compte `admin@intendant.test` utilise la valeur `demo-admin-password` du Secret de l'installation.

### Paramètres d'installation

- `values-k3d.yaml` utilise `localhost:4420` et la classe de stockage `local-path`.
- `values-client.yaml` désactive les comptes fictifs. Renseigner une origine HTTPS, des images accessibles au cluster, une classe de stockage et un Secret de l'environnement. L'exposition HTTPS et la provision d'un annuaire client relèvent de l'environnement d'accueil.
- Le chart utilise un Secret existant du même namespace. Les clés sont `postgres-password`, `api-db-password`, `keycloak-db-password`, `keycloak-admin-password`, `redis-password` et, pour la démo, `demo-admin-password` et `demo-user-password`. Utiliser des mots de passe hexadécimaux aléatoires d'au moins 24 octets, encodables dans les URI de connexion.
- Les mots de passe des rôles Postgres sont lus au premier démarrage sur un volume vide. Leur rotation nécessite de modifier les rôles en base et les références du Secret ensemble. Keycloak importe aussi le realm lors de sa création, ce qui conserve les comptes persistés lors des mises à jour.

```bash
helm upgrade --install intendant deploy/helm/intendant \
  --namespace intendant --values deploy/helm/intendant/values-client.yaml \
  --values /chemin/values-environnement.yaml --wait
```

Le chart couvre le noyau API et web avec Keycloak, Postgres et Redis. Les profils d'ingestion asynchrone, ERP et Langfuse restent disponibles dans Docker Compose. L'infrastructure AWS et le pipeline de déploiement cloud restent dans la tranche suivante.

## S25 — Démo AWS en OpenTofu

[Issue #39](https://github.com/mazy06/intendant/issues/39)

| Cas BDD | Résultat attendu |
| --- | --- |
| Déployer dans la zone DNS existante | OpenTofu prévoit une EC2 en région Paris, un enregistrement DNS, un frontal ACME et une installation k3s par SSM. |
| Administrer la démo et récupérer ses identifiants | SSM cible l'instance sans SSH. L'instance lit le seul Secret Manager désigné et le remet au chart Helm sur le cluster. |
| Dépasser le budget ou sortir de la plage de démo | AWS Budgets alerte puis demande l'arrêt de l'instance. Le planificateur arrête aussi l'instance hors horaires, en heure de Paris. |
| Détruire l'environnement | La destruction supprime les ressources de la démo, y compris le disque racine. Le backend d'état et les prérequis préexistants appartiennent à l'opérateur. |

### Prérequis du compte AWS

- Une zone Route 53 **publique et déjà déléguée**, avec un sous-domaine libre. Indiquer un identifiant d'AMI Amazon Linux 2023 x86_64 épinglé à Paris, avec AWS CLI et agent SSM. Le paramètre public `/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64` permet de rechercher une AMI initiale.
- Des images Linux amd64 publiques pour l'API, le web et Caddy, référencées par digest. Construire les deux images Intendant à partir de `Dockerfile` et `frontend/Dockerfile` dans le même dépôt. Le déploiement n'envoie aucun identifiant de registre au nœud.
- Un Secret Manager **du même compte et de la région Paris**, chiffré avec la clé AWS gérée. Son JSON contient les sept clés de S24, avec pour chacune une valeur aléatoire hexadécimale d'au moins 24 octets. L'opérateur crée ce secret séparément et passe son ARN à OpenTofu. Le rôle du nœud lit ce seul secret. SSM transmet les valeurs au Secret Kubernetes, puis les fichiers temporaires sont supprimés.
- Le tag de répartition de coûts `IntendantDemo` doit être activé dans AWS Billing avant que le filtre du budget soit exploitable. L'adresse technique d'alerte reçoit la notification de seuil et sert au compte ACME. [Activation des tags de coûts](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/activating-tags.html)

### Initialiser l'état une fois

L'opérateur peut réutiliser un backend S3 privé, chiffré et versionné, ou créer le backend séparément avec ce module.

```bash
tofu -chdir=deploy/terraform/state init
tofu -chdir=deploy/terraform/state apply -var='bucket_name=<nom-unique>' \
  -var='access_log_bucket=<bucket-prive-de-journaux>'
```

Le bucket exige TLS et reste indépendant de la démo. Le bucket de journaux doit être privé et situé dans le même compte et dans la même région. Sa politique autorise `logging.s3.amazonaws.com` à écrire dans le préfixe `tofu-state/<nom-unique>/`, avec une condition sur le compte et le bucket d'état source. Conserver l'état du module d'amorçage dans un emplacement protégé. Copier `deploy/terraform/backend.hcl.example` vers `backend.hcl` et `demo.tfvars.example` vers `demo.tfvars` dans le même répertoire, puis renseigner les références du compte. Aucun mot de passe n'est requis dans ces fichiers.

### Appliquer et vérifier

Lancer pendant la plage de démo, avec le profil AWS choisi par l'opérateur. OpenTofu attend la fin de l'installation SSM et la disponibilité de l'API dans le cluster. L'émission du certificat dépend ensuite de la propagation DNS et d'ACME.

```bash
tofu -chdir=deploy/terraform init -backend-config=backend.hcl
tofu -chdir=deploy/terraform plan -var-file=demo.tfvars -out=demo.tfplan
tofu -chdir=deploy/terraform apply demo.tfplan
origin="$(tofu -chdir=deploy/terraform output -raw url)"
curl --fail --silent --show-error --retry 10 --retry-all-errors --retry-delay 15 "$origin/health"
curl --fail --silent --show-error "$origin/auth/realms/intendant/.well-known/openid-configuration"
```

Pour la recette réelle, ouvrir l'interface et se connecter avec le compte de démonstration. Vérifier la visibilité des unités française et allemande, puis ouvrir une session SSM sur l'instance retournée par `tofu output -raw instance_id`. L'API Kubernetes et SSH n'ont aucun port entrant public. Le frontal HTTPS masque les chemins d'administration Keycloak. [Systems Manager Session Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager.html)

### Exploiter et détruire

La plage par défaut est 08 h–18 h, du lundi au vendredi, en heure de Paris. L'opérateur redémarre la démo à la demande. Le planificateur tente un arrêt toutes les quinze minutes hors plage. AWS Budgets alerte à 80 % du montant mensuel configuré et demande automatiquement l'arrêt de cette EC2 à 100 %. AWS mesure les coûts avec un délai et l'IPv4 publique et le disque restent facturables pendant l'arrêt. Le seuil budgétaire n'est donc pas une garantie de montant de facture. [AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html)

```bash
tofu -chdir=deploy/terraform destroy -var-file=demo.tfvars
tofu -chdir=deploy/terraform state list
```

Après destruction, vérifier que l'état de démo est vide et confirmer dans AWS la résiliation de l'instance, la suppression de son disque, la libération de l'IPv4, l'absence de l'enregistrement DNS de démo et la suppression du budget et des planifications. La zone préexistante, son domaine, le secret et le backend d'état restent sous la responsabilité de l'opérateur.

### Vérification sans compte AWS

```bash
tofu -chdir=deploy/terraform fmt -check -recursive
for root in deploy/terraform deploy/terraform/state; do
  tofu -chdir="$root" init -backend=false -lockfile=readonly
  tofu -chdir="$root" validate
  tofu -chdir="$root" test
done
```

Ces scénarios utilisent le fournisseur AWS simulé. La création, le certificat ACME, l'action budgétaire et la destruction sur un compte AWS restent à vérifier.

## S26 — Bedrock UE et publication de la démo

[Issue #40](https://github.com/mazy06/intendant/issues/40) · [ADR-0028](../adr/0028-bedrock-demo-eu.md)

| Cas BDD | Résultat attendu |
| --- | --- |
| Les unités française et allemande appellent la passerelle | La France utilise Nova Lite et l’Allemagne Nova Micro. Les jetons renvoyés par Bedrock sont imputés à chaque unité. |
| Le budget est épuisé | La passerelle refuse avant l’invocation Bedrock. |
| Le compte arrive à échéance | L’API refuse les jetons existants à l’heure prévue et la maintenance désactive les comptes fictifs dans Keycloak. Le rôle Bedrock cesse lui aussi d’autoriser les appels. |
| La démo est publiée après les contrôles | Le pipeline publie les deux images par digest, déploie via OpenTofu et vérifie HTTPS, OIDC et deux appels Bedrock sur des textes fictifs. |

Le profil cloud dérive un pack fictif avec un budget LLM de 5 € pour le groupe et au plus 2 € par unité. Le catalogue contient des tarifs de référence et le registre applique la consommation mesurée, y compris les refus qui remontent un nombre de jetons. Les appels Converse partent de Paris par les profils géographiques UE. Les seuls modèles autorisés par IAM se trouvent à Francfort, Stockholm, Dublin et Paris. [Nova Lite](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-lite.html) · [Nova Micro](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-micro.html)

### Préparer l’environnement GitHub

La publication sur AWS est conditionnée par `DEPLOY_ENABLED=true`. Configurer d’abord un environnement GitHub protégé, par exemple `staging` pour la démo, avec les variables suivantes.

| Variable | Contenu |
| --- | --- |
| `AWS_ROLE_ARN` | Rôle AWS assumé par GitHub Actions via OIDC, limité au compte de démo et au backend. |
| `AWS_TF_STATE_BUCKET` et `AWS_TF_STATE_KEY` | Bucket privé préparé en S25 et clé dédiée à cet environnement. |
| `INTENDANT_TFVARS_JSON` | Variables S25 hors références des deux images Intendant, notamment domaine, zone, ARN du Secret Manager, adresse d’alerte et digest de Caddy. |
| `INTENDANT_DEMO_EXPIRES_AT` | Échéance UTC absolue au format RFC 3339, dans les sept jours suivant le déploiement. |

Les deux packages d’images GHCR doivent être lisibles par le nœud. Utiliser un créneau de démonstration et une instance déjà démarrée si l’environnement existe. Le pipeline vérifie les contrôles de qualité, Helm sur k3d et OpenTofu, publie les images, attend Systems Manager et confirme le certificat ainsi que la découverte OIDC. L’URL vérifiée apparaît dans l’environnement GitHub et dans le résumé du job.

Partager les identifiants fictifs des profils comptables uniquement. Le Secret Manager initialise les comptes lors de la création du royaume. Une nouvelle échéance ne réactive pas les comptes déjà désactivés. L’opérateur peut préparer un nouveau royaume de démo ou réactiver explicitement les comptes destinés à un nouveau créneau. Les mots de passe initialisés par PostgreSQL et Keycloak suivent le fonctionnement décrit en S24.

Les tests locaux et CI utilisent des réponses Bedrock simulées. La publication réelle exige les prérequis S25, un compte AWS autorisé à invoquer les profils choisis et l’activation explicite du pipeline. Dès la publication vérifiée, reprendre l’URL depuis l’environnement GitHub dans le README.

## S27 — Critères de sortie du noyau

Le 12 décembre 2026, la recette a retenu **BU Maintenance** sous Exemple France. Elle ajoute un groupe à une copie de l’export SCIM, le mappe à une UO et déclare un budget. Elle vérifie les valeurs héritées et les droits des deux comptes, sans mutation du pack partagé.

| Règle | Exemple vérifié |
|---|---|
| Ajouter une BU par configuration | Maintenance est ajoutée et validée en 4,107 s dans la recette locale. |
| Résoudre les règles à leur niveau | Maintenance fixe 120 € dans sa surcharge et hérite d’Odoo et du seuil de 0,95. |
| Restreindre les droits par unité | Le membre français voit la nouvelle BU et le périmètre du membre allemand demeure limité à son unité. |
| Présenter des résultats par périmètre | Le rapport de rejeu ventile 13 cas par langue et par unité. |
| Montrer le parcours | Le README mène à la commande locale, au script et à la vidéo. L’URL publique dépend de la recette AWS S26. |

[Recette chronométrée et rapport](../demo/recette-s27.md) · [Script de démo](../demo/script-demo.md) · [Kit d’avant-vente](../demo/kit-avant-vente.md)
