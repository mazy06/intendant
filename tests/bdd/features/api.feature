# language: fr
@noyau
Fonctionnalité: API de la plateforme : santé, configuration effective et contrat OpenAPI
  Afin de voir la démonstration tourner et de brancher l'interface sans configuration manuelle
  En tant que développeur ou recruteur qui découvre le projet
  Je veux une API qui dit si elle est prête et qui expose la configuration effective d'une UO

  Contexte:
    Étant donné l'API servant le pack du groupe Exemple Industries, son annuaire importé

  Scénario: L'API répond vivante sans consulter ses dépendances
    Étant donné un Redis injoignable
    Quand on demande "/health/live"
    Alors la réponse a le code 200
    Et le statut est "ok"

  Scénario: L'API est prête quand ses dépendances répondent
    Étant donné un Redis joignable
    Quand on demande "/health"
    Alors la réponse a le code 200
    Et la dépendance "redis" est "ok"
    Et la dépendance "pack" est "ok"

  Scénario: Une dépendance injoignable rend l'API non prête, sans divulguer son adresse
    Étant donné un Redis injoignable
    Quand on demande "/health"
    Alors la réponse a le code 503
    Et le statut est "degrade"
    Et la dépendance "redis" est "indisponible"
    Et la réponse ne contient pas l'adresse de Redis

  Plan du scénario: La configuration effective dépend de l'UO
    Étant donné l'utilisateur "<utilisateur>" connecté
    Quand on demande la configuration effective de "<uo>"
    Alors la réponse a le code 200
    Et le paramètre "products.documents.max_auto_amount" vaut <plafond> fixé par "<origine>"

    Exemples:
      | utilisateur                          | uo                                 | plafond | origine                                   |
      | bruno.petit@exemple-industries.test  | exemple-france/bu-services         | 5000    | pack.yaml                                 |
      | clara.weber@exemple-industries.test  | exemple-deutschland/bu-equipements | 2000    | overlays/exemple-deutschland/_entite.yaml |

  Scénario: Les références de secrets sont masquées
    Étant donné l'utilisateur "clara.weber@exemple-industries.test" connecté
    Quand on demande la configuration effective de "exemple-deutschland/bu-equipements"
    Alors le paramètre "connectors.erp.endpoint" est un secret masqué
    Et la réponse ne contient pas "ERPNEXT_DE_URL"

  Scénario: Le contrat OpenAPI est versionné et publié dans le dépôt
    Quand on demande "/openapi.json"
    Alors la réponse a le code 200
    Et le contrat est celui de docs/api/openapi.json
    Et toutes les routes métier commencent par "/v1/"
