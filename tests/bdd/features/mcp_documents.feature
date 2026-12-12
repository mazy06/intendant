# language: fr
@securite @s22
Fonctionnalité: Consulter les factures par MCP avec les droits de l'utilisateur

  Scénario: Le serveur publie ses métadonnées et exige un jeton destiné au MCP
    Alors les métadonnées MCP désignent Keycloak
    Et un appel sans jeton ou avec un jeton de l'API est refusé

  Scénario: Seul un client inscrit avec la permission de lecture peut utiliser le serveur
    Alors un client inconnu ou sans permission de lecture est refusé

  Scénario: La recherche et la lecture utilisent le périmètre du compte
    Alors la recherche retourne seulement les factures de l'unité autorisée
    Et une pièce hors périmètre reçoit la même réponse qu'une pièce absente

  Scénario: Les valeurs de la facture restent du contenu structuré
    Alors une instruction dans la référence reste une donnée sans action

  Scénario: Le quota borne les appels et leur audit exclut le contenu
    Alors un appel après épuisement du quota est refusé et audité

  Plan du scénario: L'API et les validations isolent deux unités avec des jetons signés
    Alors le comptable "<compte>" voit uniquement ses pièces et validations
    Et le détail, l'original et la décision d'une pièce étrangère sont indisponibles pour "<compte>"

    Exemples:
      | compte |
      | france |
      | allemagne |
