# language: fr
@noyau @multi-bu @securite
Fonctionnalité: Passerelle LLM : routage, coût et budget par UO
  Afin de maîtriser le coût et la confidentialité par UO
  En tant que responsable du budget IA d'une BU
  Je veux que chaque appel LLM passe par une passerelle qui route, mesure et plafonne

  Contexte:
    Étant donné le pack du groupe Exemple Industries
    Et un fournisseur LLM simulé qui répond avec 1000 jetons d'entrée et 500 jetons de sortie
    Et l'acteur "local:conformite"

  Scénario: Le modèle est celui de la configuration effective de l'UO
    Quand "exemple-france/bu-services" appelle la passerelle pour le produit "documents"
    Alors l'appel est envoyé au modèle "claude-sonnet-5-5"
    Et le coût de l'appel est imputé à "exemple-france/bu-services" pour le produit "documents"

  Scénario: Une tâche sensible part vers le modèle hébergé dans la zone exigée
    Quand "exemple-deutschland/bu-equipements" appelle la passerelle pour une tâche sensible
    Alors l'appel est envoyé au modèle "local/modele-heberge-en-allemagne"

  Scénario: Une tâche sensible sans modèle imposé est refusée avant l'envoi
    Quand "exemple-france/bu-services" appelle la passerelle pour une tâche sensible
    Alors l'appel est refusé pour "routage"
    Et aucun appel n'a été envoyé au fournisseur

  Scénario: Un appel qui dépasserait le budget mensuel de l'UO est refusé avant l'envoi
    Étant donné que "exemple-france/bu-services" a déjà dépensé 199,99 € ce mois-ci
    Quand "exemple-france/bu-services" appelle la passerelle pour le produit "documents"
    Alors l'appel est refusé pour "budget"
    Et aucun appel n'a été envoyé au fournisseur

  Scénario: Les dépenses d'une BU comptent dans le budget de son entité
    Étant donné que "exemple-deutschland/bu-equipements" a déjà dépensé 399,99 € ce mois-ci
    Quand "exemple-deutschland" appelle la passerelle pour le produit "documents"
    Alors l'appel est refusé pour "budget"

  Scénario: Le budget d'une autre BU n'est pas touché
    Étant donné que "exemple-france/bu-services" a déjà dépensé 199,99 € ce mois-ci
    Quand "exemple-france/bu-equipements" appelle la passerelle pour le produit "documents"
    Alors l'appel est envoyé au modèle "claude-sonnet-5-5"

  Scénario: Chaque appel est tracé et audité sans le contenu du prompt
    Quand "exemple-france/bu-services" appelle la passerelle pour le produit "documents"
    Et "exemple-france/bu-services" appelle la passerelle pour une tâche sensible
    Alors le journal d'audit contient un appel "accepte" et un appel "refuse_routage" pour l'UO "exemple-france/bu-services"
    Et une trace "llm.complete" porte "intendant.uo" = "exemple-france/bu-services" et "intendant.product" = "documents"
    Et ni les instructions ni les données de l'appel n'apparaissent dans le journal, les traces et les logs
