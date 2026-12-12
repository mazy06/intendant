# language: fr
Fonctionnalité: Demander un brouillon ERP par MCP

  Plan du scénario: Le pack décide si une demande doit attendre une revue web
    Étant donné une facture approuvée avec la politique de brouillon MCP "<mode>" dans "<unité>"
    Quand un comptable demande deux fois le brouillon par MCP
    Alors le statut de la demande est "<statut>"
    Et le nombre d'écritures dans l'ERP est "<avant>"
    Quand un comptable approuve la demande web si elle est en attente
    Alors le nombre d'écritures dans l'ERP est "1"

    Exemples:
      | mode       | statut                | avant | unité                             |
      | direct     | brouillon_cree        | 1     | exemple-france/bu-services        |
      | validation | en_attente_validation | 0     | exemple-france/bu-services        |
      | validation | en_attente_validation | 0     | exemple-deutschland/bu-equipements |

  @securite @s22
  Scénario: Le scope MCP et les droits web restent distincts
    Étant donné une facture approuvée avec la politique de brouillon MCP "validation" dans "exemple-france/bu-services"
    Alors le client sans scope de brouillon ne peut rien demander
    Quand un comptable demande deux fois le brouillon par MCP
    Alors un compte sans rôle et une version dépassée ne déclenchent aucun envoi


  Scénario: Une réponse ERP perdue se reprend après redémarrage
    Étant donné une facture approuvée avec la politique de brouillon MCP "direct" dans "exemple-france/bu-services"
    Quand l'ERP crée le brouillon mais ne répond plus
    Alors une demande rejouée après redémarrage retrouve le brouillon existant
    Et le nombre d'écritures dans l'ERP est "1"

  Scénario: Un refus web interdit l'émission et reste stable
    Étant donné une facture approuvée avec la politique de brouillon MCP "validation" dans "exemple-france/bu-services"
    Quand un comptable demande deux fois le brouillon par MCP
    Alors un refus de la demande interdit toute émission
    Et le nombre d'écritures dans l'ERP est "0"

  @securite @s22
  Scénario: Une facture reste hors d'atteinte pour un compte d'une autre unité
    Étant donné une facture approuvée avec la politique de brouillon MCP "direct" dans "exemple-france/bu-services"
    Alors la demande hors unité est indistinguable d'une pièce absente
    Et le nombre d'écritures dans l'ERP est "0"

  @securite @s22
  Scénario: Une facture non approuvée reste sans demande ni écriture
    Étant donné une facture reçue en attente de validation
    Alors le comptable ne peut pas demander de brouillon
    Et le nombre d'écritures dans l'ERP est "0"
