# language: fr
Fonctionnalité: Documents d'achat fictifs avec vérité terrain
  Pour mesurer la précision de l'extraction du produit A sans annotation manuelle,
  le générateur produit commandes, factures et avoirs en PDF et en formats électroniques,
  avec la valeur exacte et la position de chaque champ.

  Contexte:
    Étant donné le groupe "eti-standard" généré avec la graine 42

  Scénario: Les achats relient commande, réception, facture et avoir
    Alors chaque facture référence une commande et la réception de cette commande
    Et chaque avoir référence une facture du même fournisseur
    Et la facture porte les quantités reçues
    Et le groupe compte entre 550 et 650 documents, en français et en allemand

  Scénario: Chaque champ de la vérité terrain se lit à sa position dans le PDF
    Alors le texte de chaque champ se trouve dans sa boîte, sur sa page, pour chaque document

  Scénario: Une facture longue tient sur plusieurs pages
    Alors au moins une facture compte deux pages avec des champs positionnés sur la page 2

  Scénario: Les mises en page varient selon le fournisseur
    Alors chaque langue utilise 3 mises en page
    Et un fournisseur garde toujours la même mise en page

  Scénario: Les factures électroniques suivent la norme de leur pays
    Alors les factures françaises existent en "factur-x, cii" et les allemandes en "ubl, xrechnung"
    Et chaque fichier électronique est valide selon son schéma XSD
    Et les numéros et montants des fichiers électroniques sont ceux de la vérité terrain

  Scénario: Le Factur-X embarque le XML de la facture
    Alors chaque Factur-X contient un XML CII de même numéro et même total

  Scénario: Le jeu d'évaluation du produit A accompagne les données
    Alors le jeu d'évaluation liste chaque facture et chaque avoir avec ses valeurs attendues
    Et chaque fichier cité par le jeu d'évaluation existe
