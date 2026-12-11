# language: fr
@noyau @multi-bu @securite
Fonctionnalité: Traitement en étapes avec pause pour validation humaine et reprise
  Afin que les agents restent pilotables et reprennent après une panne
  En tant que concepteur d'un agent métier
  Je veux décrire un traitement en étapes qui peut s'interrompre pour une validation humaine et reprendre

  Contexte:
    Étant donné le pack du groupe Exemple Industries
    Et l'acteur "local:comptable"

  Scénario: Un montant sous le plafond de l'UO est approuvé sans intervention
    Quand "exemple-france/bu-services" lance l'approbation de la dépense "F-118" de 3000 €
    Alors le traitement est "termine" avec la décision "approuve_auto"

  Scénario: Un montant au-dessus du plafond de l'UO attend une validation humaine
    Quand "exemple-deutschland/bu-equipements" lance l'approbation de la dépense "R-42" de 3000 €
    Alors le traitement est "en_attente" à l'étape "validation_humaine"

  Scénario: La décision humaine reprend le traitement après un redémarrage
    Étant donné que "exemple-deutschland/bu-equipements" a lancé l'approbation de la dépense "R-42" de 3000 €
    Et que le processus redémarre
    Quand "local:daf-allemagne" approuve le traitement pour "exemple-deutschland/bu-equipements"
    Alors le traitement est "termine" avec la décision "approuve"

  Scénario: Un rejet humain termine le traitement sans l'enregistrer
    Étant donné que "exemple-deutschland/bu-equipements" a lancé l'approbation de la dépense "R-42" de 3000 €
    Quand "local:daf-allemagne" rejette le traitement pour "exemple-deutschland/bu-equipements"
    Alors le traitement est "termine" avec la décision "rejete"

  Scénario: Une autre UO ne peut pas décider à la place de celle du traitement
    Étant donné que "exemple-deutschland/bu-equipements" a lancé l'approbation de la dépense "R-42" de 3000 €
    Quand "local:daf-france" approuve le traitement pour "exemple-france"
    Alors la décision est refusée
    Et le traitement est "en_attente" à l'étape "validation_humaine"

  Scénario: Un traitement déjà terminé ne se reprend pas
    Étant donné que "exemple-france/bu-services" a lancé l'approbation de la dépense "F-118" de 3000 €
    Quand "local:daf-france" approuve le traitement pour "exemple-france/bu-services"
    Alors la décision est refusée

  Scénario: Chaque étape est tracée et auditée avec l'UO
    Étant donné que "exemple-deutschland/bu-equipements" a lancé l'approbation de la dépense "R-42" de 3000 €
    Quand "local:daf-allemagne" approuve le traitement pour "exemple-deutschland/bu-equipements"
    Alors le journal d'audit contient, pour "exemple-deutschland/bu-equipements", les étapes "controle_plafond, validation_humaine, enregistrement"
    Et le lancement et la reprise y sont attribués à "local:comptable" et "local:daf-allemagne"
    Et chaque étape a une trace avec "intendant.uo" = "exemple-deutschland/bu-equipements"
