# language: fr
@produit-a @noyau
Fonctionnalité: Décider de la validation des pièces après les contrôles

  Contexte:
    Étant donné le pack du groupe Exemple Industries
    Et le dossier surveillé de "exemple-france/bu-services"
    Et un fournisseur référencé dans cette unité

  Scénario: Une pièce fiable et conforme sous plafond est validée automatiquement
    Étant donné une facture PDF dont les preuves ont une confiance de "0.95"
    Quand on relève les sources de "exemple-france/bu-services"
    Alors la version 1 est validée automatiquement

  Scénario: Une facture électronique conforme sous plafond conserve ses preuves
    Étant donné une facture fournisseur "F-42" conforme
    Quand on relève les sources de "exemple-france/bu-services"
    Alors la version 1 est validée automatiquement
    Et le détail conserve l'origine XML du montant

  Scénario: Un champ incertain est présenté au valideur avec sa position
    Étant donné une facture PDF dont les preuves ont une confiance de "0.91"
    Quand on relève les sources de "exemple-france/bu-services"
    Alors la pièce attend un valideur avec ses preuves positionnées

  Scénario: Le plafond de l'unité reste impératif
    Étant donné un plafond automatique de 119 euros dans cette unité
    Et une facture PDF dont les preuves ont une confiance de "0.99"
    Quand on relève les sources de "exemple-france/bu-services"
    Alors la pièce attend un valideur avec ses preuves positionnées

  Scénario: Un changement d'IBAN demande toujours une validation humaine
    Étant donné une facture fournisseur "F-42" avec "un autre IBAN valide"
    Quand on relève les sources de "exemple-france/bu-services"
    Alors la file de validation propose la pièce avec le motif "changement_iban"

  @securite @s22
  Scénario: La file et la décision vérifient l'unité et le rôle du compte
    Étant donné une facture fournisseur "F-42" conforme à valider
    Quand on relève les sources de "exemple-france/bu-services"
    Alors seuls les comptables autorisés de cette unité peuvent décider

  @multi-bu @securite @s22
  Scénario: Chaque comptable voit les pièces de son unité
    Étant donné le dossier surveillé de "exemple-deutschland/bu-equipements"
    Et une facture électronique du fournisseur de démonstration allemand dans son unité
    Et une facture fournisseur "F-42" conforme à valider
    Quand on relève les sources de "exemple-deutschland/bu-equipements"
    Et on relève les sources de "exemple-france/bu-services"
    Alors les files des deux comptables restent distinctes

  @multi-bu
  Scénario: La file se limite à l'unité choisie dans la barre latérale et à ses sous-unités
    Étant donné le dossier surveillé de "exemple-deutschland/bu-equipements"
    Et une facture électronique du fournisseur de démonstration allemand dans son unité
    Et une facture fournisseur "F-42" conforme à valider
    Quand on relève les sources de "exemple-deutschland/bu-equipements"
    Et on relève les sources de "exemple-france/bu-services"
    Alors un compte des deux entités ne voit que la file de l'entité choisie

  Scénario: Une correction validée après redémarrage crée un candidat d'évaluation
    Étant donné une facture fournisseur "F-42" conforme à valider
    Quand on relève les sources de "exemple-france/bu-services"
    Et le comptable valide la correction du numéro après réouverture de l'API
    Alors la décision est enregistrée avec l'acteur et la version 2
    Et la correction du numéro est un candidat d'évaluation versionné
    Et un envoi sur l'ancienne version est refusé

  Scénario: Un rejet humain exige un motif et clôt la pièce
    Étant donné une facture fournisseur "F-42" conforme à valider
    Quand on relève les sources de "exemple-france/bu-services"
    Et le comptable rejette la pièce avec un motif
    Alors la pièce rejetée sort de la file de validation

  Scénario: Chaque pièce d'un lot reçoit sa propre décision
    Étant donné un lot PDF de deux factures à valider
    Quand on relève les sources de "exemple-france/bu-services"
    Et le comptable valide la première facture du lot
    Alors seule la seconde facture du lot reste à valider

  Scénario: Retrouver une pièce située sur une autre page
    Étant donné un lot PDF de deux factures à valider
    Quand on relève les sources de "exemple-france/bu-services"
    Alors la recherche et les filtres s'appliquent avant la pagination

  Scénario: Les listes réutilisent les règles d'une unité pendant une seule requête
    Étant donné le dossier surveillé de "exemple-deutschland/bu-equipements"
    Et une facture électronique du fournisseur de démonstration allemand dans son unité
    Et deux factures à valider dans l'unité française
    Quand on relève les sources de "exemple-deutschland/bu-equipements"
    Et on relève les sources de "exemple-france/bu-services"
    Alors chaque liste charge les règles une fois par unité et prend en compte leur changement

  Scénario: Deux demandes simultanées ne peuvent valider la même version
    Étant donné une facture fournisseur "F-42" conforme à valider
    Quand on relève les sources de "exemple-france/bu-services"
    Alors une seule des deux validations simultanées est enregistrée
