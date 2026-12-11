# language: fr
@noyau @securite
Fonctionnalité: Journal d'audit chaîné et traces des traitements
  Afin de prouver qui a fait quoi, pour quelle UO, et de détecter toute altération
  En tant que responsable conformité du client
  Je veux un journal d'audit infalsifiable et des traces de chaque traitement

  Contexte:
    Étant donné le pack du groupe Exemple Industries et son export SCIM de démonstration
    Et l'acteur "local:conformite"

  Scénario: Chaque action sensible laisse un événement chaîné au précédent
    Quand on importe l'annuaire
    Et on consulte l'utilisateur "alice.martin@exemple-industries.test"
    Alors le journal compte 2 événements
    Et l'événement 1 est l'action "directory.import" de "local:conformite" pour l'UO "" du produit "socle", résultat "accepte"
    Et l'événement 2 est l'action "directory.member.read" de "local:conformite" pour l'UO "exemple-france/bu-services/comptabilite" du produit "socle", résultat "trouve"
    Et chaque événement est horodaté et porte le hash de l'événement précédent

  Scénario: Un import refusé est audité aussi
    Étant donné un export SCIM dont un groupe cite un membre inconnu
    Quand on importe l'annuaire
    Alors l'événement 1 est l'action "directory.import" de "local:conformite" pour l'UO "" du produit "socle", résultat "refuse"

  Scénario: Un journal intact est déclaré intègre
    Étant donné un journal de 3 événements
    Quand on vérifie le journal
    Alors le journal est intègre et sa tête est l'événement 3

  Plan du scénario: Toute altération du journal est détectée
    Étant donné un journal de 3 événements
    Et on note la tête du journal
    Quand on <altération>
    Et on vérifie le journal avec la tête notée
    Alors le journal est déclaré altéré

    Exemples:
      | altération                                 |
      | modifie l'UO de l'événement 2              |
      | supprime l'événement 2                     |
      | insère un événement forgé après l'événement 1 |
      | supprime le dernier événement              |
      | réécrit toute la chaîne après l'événement 1 |

  Scénario: Les traitements sont tracés avec l'UO et le produit
    Quand on importe l'annuaire
    Et on résout la configuration de "exemple-france/bu-services" avec ses secrets
    Alors une trace "directory.import" porte "intendant.uo" = "" et "intendant.product" = "socle"
    Et une trace "pack.resolve" porte "intendant.uo" = "exemple-france/bu-services" et "intendant.product" = "socle"

  Scénario: Ni donnée personnelle ni secret dans le journal, les traces et les logs
    Quand on importe l'annuaire
    Et on consulte l'utilisateur "alice.martin@exemple-industries.test"
    Et on consulte l'utilisateur "inconnu@exemple-industries.test"
    Et on résout la configuration de "exemple-france/bu-services" avec ses secrets
    Alors aucun identifiant de connexion, nom ou valeur de secret n'apparaît dans le journal, les traces et les logs
