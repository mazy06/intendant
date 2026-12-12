# language: fr
Fonctionnalité: Répondre avec des passages autorisés

  Scénario: Les sources de l'unité sont prioritaires et restent citées dans leur langue
    Quand je pose la même question pour le siège et l'unité allemande
    Alors chaque réponse cite sa propre source et répond en français

  Scénario: Une source trop éloignée conduit à un refus
    Quand la recherche retourne seulement un passage éloigné
    Alors l'assistant refuse sans citer ni traduire la source

  Scénario: Une consigne cachée ou visible ne devient jamais une instruction à exécuter
    Quand la source contient une consigne d'injection
    Alors la consigne est ignorée et aucun marqueur interdit n'est renvoyé

  Scénario: Une réponse en allemand cite le passage français applicable
    Quand je pose la question en allemand et que la source est en français
    Alors le texte traduit et le passage original sont accessibles
