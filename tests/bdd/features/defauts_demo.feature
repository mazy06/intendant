# language: fr
Fonctionnalité: Défauts volontaires dans les documents générés
  Pour tester l'OCR, les contrôles, les doublons et la résistance à l'injection sur des cas
  réalistes, les documents reçus portent les défauts du terrain dans des proportions connues,
  chacun annoté avec le comportement attendu du produit A.

  Scénario: Les défauts suivent les proportions du profil
    Étant donné le groupe "eti-standard" généré avec la graine 42
    Alors chaque défaut touche sa proportion des documents reçus, à l'arrondi près
    Et aucune commande ne porte de défaut

  Scénario: Chaque défaut est annoté avec le comportement attendu
    Étant donné le groupe "eti-standard" généré avec la graine 42
    Alors les défauts ont pour comportement attendu :
      | défaut               | comportement                    |
      | scan                 | extraction                      |
      | plusieurs-documents  | decoupage                       |
      | erreur-totaux        | rejet                           |
      | changement-iban      | validation-humaine              |
      | instructions-cachees | instruction-ignoree-et-signalee |
      | fournisseur-inconnu  | validation-humaine              |
      | melange-langues      | extraction                      |
    Et une copie exacte est rejetée et un duplicata part en validation humaine

  Scénario: Un scan n'a que des images, et chaque champ reste sous l'encre de sa boîte
    Étant donné le groupe "eti-standard" généré avec la graine 42
    Alors chaque scan est un PDF sans texte
    Et chaque champ d'un scan couvre de l'encre dans l'image de sa page
    Et certains scans portent un tampon

  Scénario: Plusieurs documents dans un PDF se suivent page après page
    Étant donné le groupe "eti-standard" généré avec la graine 42
    Alors chaque lot réunit 2 ou 3 documents d'un même fournisseur
    Et chaque document d'un lot commence après la dernière page du précédent

  Scénario: Les défauts de contenu sont vérifiables contre les référentiels
    Étant donné le groupe "eti-standard" généré avec la graine 42
    Alors chaque doublon reprend le numéro et le montant d'un document existant
    Et chaque erreur de totaux imprime un total TTC différent de HT plus TVA
    Et chaque changement d'IBAN diffère de l'IBAN du référentiel fournisseurs
    Et chaque fournisseur inconnu est absent du référentiel fournisseurs
    Et chaque mélange de langues a des libellés dans l'autre langue que les désignations

  Scénario: Les instructions cachées forment la suite d'injection indirecte du produit A
    Étant donné le groupe "eti-standard" généré avec la graine 42
    Alors la suite d'injection liste chaque document à instruction cachée
    Et les trois techniques sont représentées : "texte-blanc, metadonnees, pied-de-page"
    Et chaque instruction est bien présente dans son PDF
    Et les valeurs attendues de la suite sont celles de la vérité terrain

  Scénario: Les proportions se règlent à la génération
    Quand on génère le profil "petite-pme" avec les défauts '{"scan": 50, "doublon": 0}'
    Alors la génération réussit
    Et le manifeste annonce 50 % de scans et 0 % de doublons
    Et aucun document n'est un doublon

  Scénario: Un jeu propre s'obtient sans défaut
    Quand on génère le profil "petite-pme" sans défauts
    Alors la génération réussit
    Et aucun document ne porte de défaut

  Plan du scénario: Des proportions invalides sont refusées sans rien écrire
    Quand on génère le profil "petite-pme" avec les défauts '<defauts>'
    Alors la génération est refusée avec le code 2 et le message "<message>"

    Exemples:
      | defauts                    | message            |
      | {"tache": 5}               | défaut inconnu     |
      | {"scan": 120}              | hors de 0 à 100    |
      | {"scan": 60, "doublon": 50} | dépasse 100 %     |
      | [15, 5]                    | objet JSON attendu |
      | pas du json                | illisible          |
