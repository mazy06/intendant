# language: fr
Fonctionnalité: Générateur déterministe du groupe fictif
  Pour évaluer chaque produit sur des données réalistes dont la vérité terrain est connue,
  un développeur génère en une commande un groupe fictif complet et reproductible.

  Scénario: Générer le groupe standard
    Quand on génère le profil "eti-standard" avec la graine 42
    Alors la génération réussit
    Et l'annuaire compte 1500 salariés
    Et les référentiels contiennent des fournisseurs français et allemands
    Et toutes les données sont marquées fictives

  Scénario: La même graine donne exactement les mêmes fichiers
    Quand on génère le profil "eti-standard" avec la graine 42
    Et on génère à nouveau le profil "eti-standard" avec la graine 42
    Alors les deux générations sont identiques octet pour octet

  Scénario: Une autre graine donne d'autres données
    Quand on génère le profil "eti-standard" avec la graine 42
    Et on génère à nouveau le profil "eti-standard" avec la graine 7
    Alors les deux générations diffèrent

  Scénario: Les comptes de démonstration existants sont conservés
    Quand on génère le profil "eti-standard" avec la graine 42
    Alors l'annuaire contient "bruno.petit@exemple-industries.test" dans les groupes "GRP-FR-SERVICES, GRP-FR-EQUIPEMENTS"
    Et l'annuaire contient "david.roux@exemple-industries.test" inactif
    Et l'annuaire contient "admin@intendant.test" dans les groupes "GRP-ADMIN-LOCAL-FR, GRP-ADMIN-LOCAL-DE"

  Plan du scénario: L'annuaire généré donne exactement les droits de la vérité terrain
    Quand on génère le profil "<profil>" avec la graine 42
    Et on importe l'annuaire généré dans le pack "<pack>"
    Alors les droits de chaque salarié sont ceux de la vérité terrain

    Exemples:
      | profil       | pack          |
      | eti-standard | exemple-groupe |
      | petite-pme   | exemple-pme    |

  Scénario: Un profil inconnu est refusé
    Quand on génère le profil "geant" avec la graine 42
    Alors la génération est refusée avec le code 2
    Et aucun fichier n'est écrit

  Scénario: Un dossier qui ne vient pas du générateur n'est jamais écrasé
    Étant donné un dossier de sortie contenant "notes.txt"
    Quand on génère le profil "eti-standard" avec la graine 42
    Alors la génération est refusée avec le code 2
    Et le dossier ne contient que "notes.txt"
