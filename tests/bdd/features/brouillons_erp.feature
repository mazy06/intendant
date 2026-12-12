# language: fr
@produit-a
Fonctionnalité: Créer un brouillon ERP après validation

  Plan du scénario: Le pack dirige chaque unité vers son ERP
    Étant donné une facture reçue dans "<unité>" avec le connecteur "<erp>"
    Quand le comptable valide cette facture
    Alors "<erp>" contient un seul brouillon pour la facture

    Exemples:
      | unité                               | erp     |
      | exemple-france/bu-services           | odoo    |
      | exemple-france/bu-equipements        | odoo    |
      | exemple-deutschland/bu-equipements   | erpnext |

  Scénario: Sans ERP déclaré, la facture approuvée est exportée
    Étant donné une facture reçue dans "exemple-france/bu-services" sans ERP
    Quand le comptable valide cette facture
    Alors un seul CSV est créé pour la facture

  Scénario: Une pièce rejetée reste sans écriture
    Étant donné une facture reçue dans "exemple-france/bu-services" avec le connecteur "odoo"
    Quand le comptable rejette cette facture
    Alors aucune écriture n'est effectuée

  Scénario: Le brouillon reprend la référence corrigée par le comptable
    Étant donné une facture reçue dans "exemple-france/bu-services" avec le connecteur "odoo"
    Quand le comptable valide la correction du numéro
    Alors "odoo" contient un seul brouillon pour la facture
    Et la référence envoyée est "F-19-C"

  Scénario: Une réponse perdue après création ne double pas le brouillon
    Étant donné une facture reçue dans "exemple-france/bu-services" avec le connecteur "odoo"
    Et un ERP qui devient indisponible après avoir créé le brouillon
    Quand le comptable valide cette facture
    Alors la facture validée figure parmi les traitements en échec
    Quand l'opérateur reprend l'envoi après redémarrage
    Alors "odoo" contient un seul brouillon pour la facture
    Et la facture figure de nouveau parmi les traitements terminés

  Scénario: Une facture arrivée par e-mail va de la relève au brouillon
    Étant donné un e-mail avec une facture PDF fiable
    Quand la relève de la boîte reçoit le message
    Alors "odoo" contient un seul brouillon pour la facture
    Et le message est marqué comme traité
