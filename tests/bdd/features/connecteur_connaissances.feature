# language: fr
Fonctionnalité: Synchroniser un dossier de connaissances avec ses droits

  Scénario: Auditer le partage d'une BU vers tout le groupe
    Étant donné un dossier FR et DE avec les groupes de l'annuaire
    Et une pièce française partagée avec l'ensemble du personnel
    Quand j'audite le dossier
    Alors le document trop partagé est signalé sans créer de catalogue
    Quand je synchronise en mode "strict"
    Alors la synchronisation est bloquée
    Quand je synchronise en mode "conformes"
    Alors seules les deux pièces conformes sont admises

  Scénario: Synchroniser les ajouts, modifications, suppressions et droits
    Étant donné un dossier FR et DE avec les groupes de l'annuaire
    Quand je synchronise en mode "strict"
    Alors seules les deux pièces conformes sont admises
    Étant donné une mise à jour de la source et de l'annuaire
    Quand je synchronise en mode "strict"
    Alors la mise à jour distingue les quatre types de changement
    Quand je synchronise en mode "strict"
    Alors le rejeu ne signale aucun changement

  Scénario: Retirer une pièce lorsqu'elle devient trop partagée
    Étant donné un dossier FR et DE avec les groupes de l'annuaire
    Quand je synchronise en mode "strict"
    Étant donné que les droits d'une pièce admise débordent de son unité
    Quand je synchronise en mode "conformes"
    Alors la pièce trop partagée est retirée du catalogue

  Scénario: Suspendre un catalogue lorsque l'annuaire devient illisible
    Étant donné un dossier FR et DE avec les groupes de l'annuaire
    Quand je synchronise en mode "strict"
    Alors seules les deux pièces conformes sont admises
    Étant donné un export d'annuaire illisible
    Quand je synchronise en mode "conformes"
    Alors la source invalide suspend les admissions précédentes
