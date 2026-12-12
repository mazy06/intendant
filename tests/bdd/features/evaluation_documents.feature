# language: fr
Fonctionnalité: Porte de mise en production des documents

  Scénario: Le corpus multilingue est évalué en rejeu
    Quand je lance l'évaluation de référence des documents
    Alors le rapport contient les scores français et allemands
    Et la porte de mise en production réussit

  Scénario: Une régression au-delà de la tolérance bloque la livraison
    Étant donné un montant attendu incorrect dans le corpus
    Quand je lance l'évaluation de référence des documents
    Alors la porte de mise en production échoue
    Et le rapport désigne le seuil et la régression en cause

  Scénario: Le mode réel transmet les pièces au fournisseur autorisé
    Étant donné un fournisseur allemand compatible configuré
    Quand je lance l'évaluation réelle des documents
    Alors le rapport contient uniquement les appels autorisés et un lancement audité
    Et la porte de mise en production réussit

  Scénario: Un rejeu incomplet bloque la livraison
    Étant donné une réponse LLM manquante dans le corpus
    Quand je lance l'évaluation de référence des documents
    Alors la commande signale un rejeu inexploitable
