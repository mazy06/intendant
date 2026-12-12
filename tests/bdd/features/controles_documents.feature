# language: fr
@produit-a @noyau
Fonctionnalité: Contrôler une facture avant sa validation

  Contexte:
    Étant donné le pack du groupe Exemple Industries
    Et le dossier surveillé de "exemple-france/bu-services"
    Et un fournisseur référencé dans cette unité
    Et les factures de ce scénario sont relues par un comptable

  Scénario: Les contrôles déclarés sont exécutés sans modèle
    Étant donné une facture fournisseur "F-42" conforme
    Quand on relève les sources de "exemple-france/bu-services"
    Alors la facture est en attente de validation avec ses contrôles
    Et les totaux, les identifiants, l'IBAN, la date et les doublons sont conformes

  Scénario: Une facture allemande est contrôlée avec le référentiel de son unité
    Étant donné le dossier surveillé de "exemple-deutschland/bu-equipements"
    Et une facture électronique du fournisseur de démonstration allemand dans son unité
    Quand on relève les sources de "exemple-deutschland/bu-equipements"
    Alors la facture est en attente de validation avec ses contrôles
    Et le contrôle SIREN et SIRET est sans objet

  Plan du scénario: Un résultat déterministe anormal demande une revue
    Étant donné une facture fournisseur "F-42" avec "<defaut>"
    Quand on relève les sources de "exemple-france/bu-services"
    Alors la facture est en attente de revue des contrôles
    Et le contrôle "<controle>" a le motif "<motif>"

    Exemples:
      | defaut                 | controle            | motif                 |
      | un écart de deux cents | totaux_coherents    | ecart_totaux          |
      | un SIRET invalide      | format_siren        | siret_invalide        |
      | une TVA invalide       | format_tva_intracom | tva_invalide          |
      | un IBAN invalide       | format_iban         | iban_invalide         |
      | une date future        | date_valide         | date_implausible      |
      | une échéance passée    | date_valide         | echeance_avant_date   |

  Scénario: L'écart d'arrondi d'un centime est accepté
    Étant donné une facture fournisseur "F-42" avec "un écart d'un cent"
    Quand on relève les sources de "exemple-france/bu-services"
    Alors la facture est en attente de validation avec ses contrôles
    Et les totaux, les identifiants, l'IBAN, la date et les doublons sont conformes

  Scénario: Une copie octet pour octet ne lance pas un second traitement
    Étant donné une facture fournisseur "F-42" conforme
    Quand on relève les sources de "exemple-france/bu-services"
    Et on relève une copie identique de la facture
    Alors la copie est reconnue en double par l'ingestion

  Scénario: Un duplicata avec un numéro et un montant normalisables demande une revue
    Étant donné une facture fournisseur "F-42" conforme
    Quand on relève les sources de "exemple-france/bu-services"
    Et on relève un autre fichier pour la même opération
    Alors le duplicata est en attente de revue avec la référence de la première facture

  Scénario: Une même référence dans une autre unité n'est pas rapprochée
    Étant donné le dossier surveillé de "exemple-france/bu-equipements"
    Et une facture fournisseur "F-42" conforme
    Quand on relève les sources de "exemple-france/bu-services"
    Et on relève la même facture dans la BU Équipements
    Alors aucune facture n'est rapprochée d'une autre unité

  Plan du scénario: Le fournisseur inconnu et le changement d'IBAN appellent toujours une revue
    Étant donné une facture fournisseur "F-42" avec "<defaut>"
    Quand on relève les sources de "exemple-france/bu-services"
    Alors la facture est en attente de revue des contrôles
    Et la revue obligatoire contient "<revue>"

    Exemples:
      | defaut                 | revue               |
      | un fournisseur inconnu | fournisseur_inconnu |
      | un autre IBAN valide   | changement_iban     |
