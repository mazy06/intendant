# ADR-0027 — Démo AWS mono-instance pilotée par OpenTofu

**Statut** — Accepté pour la démo, recette AWS à effectuer

Une EC2 Amazon Linux 2023 héberge k3s et le chart livré en S24 dans `eu-west-3`. OpenTofu alloue un VPC dédié, une IPv4 stable et un enregistrement dans une zone DNS publique appartenant à l'opérateur. Caddy termine HTTPS avec ACME. Les seuls ports publics sont HTTP et HTTPS. Une association Systems Manager installe le chart et attend l'état sain de l'API. Session Manager sert à l'administration. [Associations SSM](https://docs.aws.amazon.com/systems-manager/latest/userguide/state-manager-associations-creating.html) · [HTTPS automatique Caddy](https://caddyserver.com/docs/automatic-https)

Le document SSM embarque le chart compressé et des références d'images immuables. Il contient l'ARN du secret, et le nœud récupère les valeurs avec son profil IAM. Le rôle est limité à ce secret et la configuration k3s chiffre les Secrets Kubernetes. IMDSv2 avec une limite d'un saut réserve le profil au nœud. L'état OpenTofu utilise un bucket privé, versionné et chiffré avec le verrou S3 natif. [Backend S3 OpenTofu](https://opentofu.org/docs/language/settings/backends/s3/)

Le système arrête l'instance hors horaires de démo. L'ouverture d'une plage autorise un redémarrage manuel, ce qui évite qu'un nouveau créneau relance une instance arrêtée par AWS Budgets. La cible du budget et celle des horaires sont limitées à l'instance du déploiement. La destruction supprime aussi le disque racine. Le backend et la zone DNS et le secret préexistants suivent leur propre cycle de vie.
