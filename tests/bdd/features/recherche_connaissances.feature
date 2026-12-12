# language: fr
Fonctionnalité: Recherche vectorielle avec les droits actuels

  Scénario: Les candidats sont filtrés avant la recherche de proximité
    Étant donné les passages indexés des unités française et allemande
    Quand les lecteurs des deux unités posent la même question
    Alors chaque recherche reçoit seulement les passages autorisés

  Scénario: Une révocation est appliquée dès la recherche suivante
    Étant donné les passages indexés des unités française et allemande
    Et le droit du lecteur français est retiré dans la source courante
    Quand le lecteur français relance la recherche
    Alors aucun passage français ne peut être considéré

  Scénario: Une révision obsolète ne peut servir de source
    Étant donné les passages indexés des unités française et allemande
    Et le document français est modifié après indexation
    Quand le lecteur français relance la recherche
    Alors aucun passage français ne peut être considéré
