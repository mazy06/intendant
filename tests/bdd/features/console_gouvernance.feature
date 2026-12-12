# language: fr
@gouvernance
Fonctionnalité: Consulter et mettre en pause le produit Documents par unité

  Scénario: Les coûts et l'audit sont limités aux unités accessibles
    Étant donné des coûts et des événements dans deux unités
    Alors le référent français voit ses coûts et sa configuration effective
    Et l'export d'audit vérifié ne contient que son périmètre

  Scénario: Une chaîne d'audit rompue est signalée
    Étant donné des coûts et des événements dans deux unités
    Quand un événement existant est modifié
    Alors les événements et l'export de cette chaîne sont indisponibles

  Scénario: Seul l'administrateur peut mettre en pause le produit
    Étant donné des coûts et des événements dans deux unités
    Quand l'administrateur met en pause Documents pour l'unité française
    Alors la pause s'applique immédiatement à cette unité et ses descendantes mais pas à l'autre unité
    Et la décision est enregistrée dans le journal vérifié
    Et une pièce admise reste reprenable après la levée de la pause

  Scénario: Une pause d'outil bloque les nouveaux appels et peut être levée
    Étant donné des coûts et des événements dans deux unités
    Quand l'administrateur suspend uniquement l'extraction LLM française
    Alors une passerelle déjà ouverte bloque immédiatement l'extraction et autorise la classification
    Et la levée de la pause permet de réutiliser cette même passerelle
