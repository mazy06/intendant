# language: fr
@bdd
Fonctionnalité: Choisir le dépôt des factures dans le périmètre de son unité

  Scénario: Enregistrer un dossier et relever ses documents
    Étant donné un dossier d'import de démonstration
    Quand l'administrateur choisit ce dossier et lance la relève
    Alors la pièce est reçue par le circuit d'ingestion

  Scénario: Importer une pièce provenant d'un dossier choisi sur son ordinateur
    Étant donné un dossier d'import de démonstration
    Quand l'administrateur importe une pièce sélectionnée sur son ordinateur
    Alors la pièce importée apparaît dans les factures de son unité

  Scénario: Conserver le module Factures lors d'un changement de secteur
    Étant donné un dossier d'import de démonstration
    Quand l'administrateur importe une pièce sélectionnée sur son ordinateur
    Alors les factures restent disponibles avec le secteur hérité puis la surcharge de la BU
