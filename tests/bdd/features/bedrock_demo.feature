# language: fr
Fonctionnalité: La démo en ligne route les appels vers Bedrock en Europe

  Scénario: Deux unités utilisent leur modèle et leur budget
    Étant donné le pack de démonstration Bedrock préparé
    Quand les unités française et allemande appellent la passerelle
    Alors les appels utilisent les profils Nova UE déclarés et les coûts sont imputés aux unités
    Et un budget épuisé bloque l'appel avant Bedrock
