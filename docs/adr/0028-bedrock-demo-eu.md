# ADR-0028 — Bedrock UE par la passerelle de démo

**Statut** — Implémenté, recette AWS à effectuer

L’adaptateur Converse utilise un endpoint Bedrock à Paris et deux profils géographiques UE explicites. Le pack fictif cloud conserve les règles de résolution d’unité et de budget. Il déclare Nova Lite pour la France et Nova Micro pour l’Allemagne. Le registre continue à réserver les coûts avant l’appel et à les régler sur l’usage retourné. Une mesure non confirmée après envoi conserve la réservation. [Converse](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html) · [Profils géographiques Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/geographic-cross-region-inference.html)

IMDSv2 reste limité à un saut. Le nœud assume un rôle dédié, qui autorise la seule invocation des deux profils et de leurs modèles de base dans leurs régions UE. Il renouvelle les identifiants STS dans un Secret Kubernetes monté en lecture seule. La chaîne standard du SDK les recharge grâce à `credential_process`. L’expiration absolue est appliquée par l’API et IAM. Le minuteur du nœud désactive les comptes fictifs Keycloak et invalide leurs sessions à échéance.

Le catalogue utilise les tarifs à la demande de la région d’origine Paris en dollars par million de jetons. Nova Lite est à 0,088 en entrée et 0,352 en sortie. Nova Micro est à 0,052 en entrée et 0,208 en sortie. La passerelle applique ensuite son taux de conversion en euros. [Catalogue tarifaire AWS Paris](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/current/eu-west-3/index.json)

La publication cloud utilise les images API et web par digest et appelle OpenTofu depuis un environnement GitHub protégé. Un test de fumée dans la grappe impute deux requêtes fictives aux unités via la vraie passerelle. Les tests continus utilisent des réponses simulées.
