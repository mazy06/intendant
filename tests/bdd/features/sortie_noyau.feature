# language: fr
Fonctionnalité: Décliner le noyau dans une nouvelle BU sans code

  Scénario: Ajouter la BU Maintenance au pack fictif
    Quand je rejoue la recette chronométrée S27
    Alors le pack de Maintenance est valide en moins de deux jours
    Et Maintenance applique son budget et hérite du connecteur et du seuil de validation
    Et le membre de Maintenance a accès à la BU et le membre allemand en reste isolé
