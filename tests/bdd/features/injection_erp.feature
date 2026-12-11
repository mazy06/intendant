# language: fr
Fonctionnalité: Injection du groupe fictif dans les ERP
  Pour voir le produit A créer des brouillons dans de vrais ERP différents par BU,
  la personne qui découvre la démo injecte le groupe généré dans l'ERP de chaque entité :
  Odoo pour Exemple France, ERPNext pour Exemple Deutschland.

  Contexte:
    Étant donné le groupe "eti-standard" généré avec la graine 42

  @multi-bu
  Scénario: Chaque entité est injectée dans son propre ERP
    Étant donné un ERP pour "exemple-france" et un ERP pour "exemple-deutschland"
    Quand on injecte le groupe
    Alors l'injection réussit
    Et chaque ERP contient les fournisseurs, commandes et réceptions de son entité seulement
    Et chaque commande porte l'UO qui l'a passée

  Scénario: Rejouer l'injection ne crée rien
    Étant donné un ERP pour "exemple-france" et un ERP pour "exemple-deutschland"
    Quand on injecte le groupe
    Et on injecte à nouveau le groupe
    Alors l'injection réussit
    Et la seconde injection ne crée rien et retrouve tout

  Scénario: Une entité sans ERP configuré est signalée
    Étant donné un ERP pour "exemple-france" seulement
    Quand on injecte le groupe
    Alors l'injection réussit
    Et la sortie signale que "exemple-deutschland" n'a aucun ERP configuré

  Scénario: Un ERP injoignable interrompt l'injection
    Étant donné un ERP injoignable pour "exemple-france"
    Quand on injecte le groupe
    Alors l'injection échoue avec le code 1
    Et la sortie invite à relancer l'injection

  Scénario: Un dossier qui n'est pas un jeu généré est refusé
    Étant donné un ERP pour "exemple-france" seulement
    Quand on injecte le dossier "pas-un-jeu"
    Alors l'injection échoue avec le code 2
