# language: fr
@noyau @securite
Fonctionnalité: Validation du pack par son schéma et références de secrets
  Afin de ne jamais déployer un pack incohérent ni écrire un secret en clair
  En tant qu'intégrateur qui prépare le pack d'un client
  Je veux une erreur précise dès qu'un paramètre est mal typé, inconnu,
  ou qu'un secret est mal référencé ou introuvable

  Contexte:
    Étant donné le pack du groupe Exemple Industries

  Scénario: Un paramètre mal typé rend le pack invalide
    Étant donné que la surcharge "exemple-france/bu-services" fixe "products.documents.max_auto_amount" au texte "beaucoup"
    Quand on valide le pack
    Alors le pack est invalide
    Et une erreur nomme "overlays/exemple-france/bu-services.yaml" et "products.documents.max_auto_amount"

  Scénario: Un paramètre inconnu rend le pack invalide
    Étant donné que la surcharge "exemple-france/bu-services" fixe "products.documents.max_auto_amout" à 100
    Quand on valide le pack
    Alors le pack est invalide
    Et une erreur nomme "overlays/exemple-france/bu-services.yaml" et "products.documents.max_auto_amout"

  Scénario: Une version de schéma inconnue rend le pack invalide
    Étant donné que le pack déclare la version de schéma 2
    Quand on valide le pack
    Alors le pack est invalide
    Et une erreur nomme "pack.yaml" et "schema_version"

  Scénario: Une référence de secret mal formée rend le pack invalide
    Étant donné que la surcharge "exemple-france/_entite" fixe "connectors.erp.endpoint" au texte "vault://secret/odoo"
    Quand on valide le pack
    Alors le pack est invalide
    Et une erreur nomme "overlays/exemple-france/_entite.yaml" et "connectors.erp.endpoint"

  Scénario: Un secret résolu n'est jamais affiché en clair
    Étant donné que la variable d'environnement "ODOO_FR_URL" vaut "https://odoo.exemple.fr"
    Quand on résout les secrets de "exemple-france/bu-services"
    Alors le paramètre "connectors.erp.endpoint" s'affiche "***"
    Et sa valeur révélée est "https://odoo.exemple.fr"

  Scénario: Un secret introuvable est signalé par sa référence
    Quand on résout les secrets de "exemple-france/bu-services"
    Alors la résolution échoue en citant "env://ODOO_FR_URL"
