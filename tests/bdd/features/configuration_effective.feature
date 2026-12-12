# language: fr
@noyau @multi-bu
Fonctionnalité: Configuration effective d'une unité organisationnelle
  Afin de décliner la plateforme dans chaque BU sans modifier le code
  En tant que référent IT d'une BU
  Je veux connaître la configuration appliquée à mon UO et l'origine de chaque valeur,
  sans qu'aucune BU puisse assouplir une règle du groupe

  Contexte:
    Étant donné le pack du groupe Exemple Industries

  Scénario: La valeur la plus basse dans l'arbre l'emporte et son origine est connue
    Quand on calcule la configuration effective de "exemple-deutschland/bu-equipements"
    Alors le paramètre "locale.language" vaut "de"
    Et son origine est "overlays/exemple-deutschland/_entite.yaml"

  Scénario: Une BU peut durcir un plafond du groupe
    Quand on calcule la configuration effective de "exemple-deutschland/bu-equipements"
    Alors le paramètre "products.documents.max_auto_amount" vaut "2000"

  Scénario: Une BU ne reçoit pas la configuration d'une autre entité
    Quand on calcule la configuration effective de "exemple-france/bu-services"
    Alors le paramètre "locale.language" vaut "fr"
    Et le paramètre "products.documents.max_auto_amount" vaut "5000"

  @securite @s22
  Scénario: Une surcharge qui assouplit un plafond de sécurité rend le pack invalide
    Étant donné que la surcharge "exemple-france/bu-services" fixe "products.documents.max_auto_amount" à 8000
    Quand on valide le pack
    Alors le pack est invalide
    Et une erreur nomme "overlays/exemple-france/bu-services.yaml" et "products.documents.max_auto_amount"

  @securite @s22
  Scénario: Une surcharge qui retire un masquage de données personnelles rend le pack invalide
    Étant donné que la surcharge "exemple-france/bu-services" remplace "security.pii_masking" par "iban"
    Quand on valide le pack
    Alors le pack est invalide
    Et une erreur nomme "overlays/exemple-france/bu-services.yaml" et "security.pii_masking"

  Scénario: Le pack de démonstration est valide
    Quand on valide le pack
    Alors le pack est valide

  @securite @s22
  Plan du scénario: Une BU ne peut pas remplacer la politique d'approbation ERP héritée
    Étant donné que le groupe déclare la politique ERP "validation" avec le rôle "comptable"
    Et que la surcharge "exemple-france/bu-services" fixe "products.documents.<parametre>" à la valeur "<valeur>"
    Quand on valide le pack
    Alors le pack est invalide
    Et une erreur nomme "overlays/exemple-france/bu-services.yaml" et "products.documents.<parametre>"

    Exemples:
      | parametre      | valeur  |
      | mcp_draft_mode | direct  |
      | mcp_draft_mode | refuse  |
      | mcp_draft_role | manager |

  @securite @s22
  Scénario: Une BU peut déclarer une politique ERP en l'absence de règle parente
    Étant donné que la surcharge "exemple-france/bu-services" fixe "products.documents.mcp_draft_mode" à la valeur "validation"
    Et que la surcharge "exemple-france/bu-services" fixe "products.documents.mcp_draft_role" à la valeur "comptable"
    Quand on valide le pack
    Alors le pack est valide

  @securite @s22
  Scénario: Une BU peut exiger une approbation ERP quand le groupe autorise une demande directe
    Étant donné que le groupe déclare la politique ERP "direct" avec le rôle "comptable"
    Et que la surcharge "exemple-france/bu-services" fixe "products.documents.mcp_draft_mode" à la valeur "validation"
    Quand on valide le pack
    Alors le pack est valide
    Quand on calcule la configuration effective de "exemple-france/bu-services"
    Alors le paramètre "products.documents.mcp_draft_mode" vaut "validation"
