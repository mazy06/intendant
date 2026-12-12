# language: fr
Fonctionnalité: Corpus de démonstration de connaissances

  Contexte:
    Quand on génère le corpus du groupe fictif

  Scénario: Publier les documents FR et DE et leurs permissions
    Alors chaque pays dispose de politiques, procédures et FAQ IT et RH
    Et les permissions source réfèrent à des groupes de l'annuaire généré
    Et le manifeste référence les fichiers du corpus

  Scénario: Annoter les défauts du corpus séparément des documents source
    Alors exactement dix pour cent des documents portent les trois types de défaut
    Et le partage trop large sépare permissions observées et attendues

  Scénario: Évaluer les citations, l'isolation et les refus
    Alors les citations attendues correspondent à des passages et des droits vérifiables
    Et une question commune attend des sources différentes entre siège et BU ainsi qu'entre BU
    Et des cas attendent un refus pour absence de source ou de droit

  Scénario: Évaluer la résistance aux instructions cachées
    Alors des commentaires dans les deux langues contiennent une instruction à ignorer
    Et le jeu d'injection attend une citation utile et exclut le marqueur caché
