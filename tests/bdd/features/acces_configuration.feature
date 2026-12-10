# language: fr
@noyau @securite
Fonctionnalité: Consultation de la configuration par un utilisateur connecté
  Afin de comprendre ce que je peux surcharger sans lire de YAML
  En tant que référent IT d'une BU du groupe
  Je veux consulter, une fois connecté, la configuration de mon UO, l'origine et le verrou de chaque valeur

  Contexte:
    Étant donné l'API servant le pack du groupe Exemple Industries, son annuaire importé

  Scénario: Sans jeton, aucune configuration n'est servie
    Quand on demande la configuration effective de "exemple-france/bu-services"
    Alors la réponse a le code 401

  Scénario: Un utilisateur voit ses UO et leurs descendantes, pas celles des autres pays
    Étant donné l'utilisateur "bruno.petit@exemple-industries.test" connecté
    Quand on demande la liste des UO consultables
    Alors la réponse a le code 200
    Et les UO consultables sont "exemple-france/bu-equipements, exemple-france/bu-services, exemple-france/bu-services/comptabilite"

  Scénario: Une utilisatrice d'une BU allemande ne voit que sa BU
    Étant donné l'utilisateur "clara.weber@exemple-industries.test" connecté
    Quand on demande la liste des UO consultables
    Alors les UO consultables sont "exemple-deutschland/bu-equipements"

  Scénario: Un utilisateur consulte une UO descendante de la sienne
    Étant donné l'utilisateur "bruno.petit@exemple-industries.test" connecté
    Quand on demande la configuration effective de "exemple-france/bu-services/comptabilite"
    Alors la réponse a le code 200

  Scénario: Une UO d'une autre BU est refusée et le refus est audité
    Étant donné l'utilisateur "bruno.petit@exemple-industries.test" connecté
    Quand on demande la configuration effective de "exemple-deutschland/bu-equipements"
    Alors la réponse a le code 403
    Et le journal d'audit contient le refus "configuration.read" pour "exemple-deutschland/bu-equipements", attribué au sujet de l'utilisateur

  Scénario: Une UO inconnue est refusée comme une UO interdite
    Étant donné l'utilisateur "clara.weber@exemple-industries.test" connecté
    Quand on demande la configuration effective de "exemple-italia"
    Alors la réponse a le code 403

  Scénario: Un utilisateur absent de l'annuaire ne voit rien
    Étant donné l'utilisateur "inconnu@exemple-industries.test" connecté
    Quand on demande la liste des UO consultables
    Alors aucune UO n'est consultable

  Scénario: Les valeurs verrouillées sont signalées avec le fichier qui les verrouille
    Étant donné l'utilisateur "clara.weber@exemple-industries.test" connecté
    Quand on demande la configuration effective de "exemple-deutschland/bu-equipements"
    Alors le paramètre "security.audit" est verrouillé par "produit/defaults.yaml"
    Et le paramètre "locale.language" n'est pas verrouillé
