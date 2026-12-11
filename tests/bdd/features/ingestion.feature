# language: fr
@noyau @produit-a
Fonctionnalité: Ingestion depuis un dossier surveillé et une boîte email
  Afin de ne plus saisir les factures à la main
  En tant que comptable fournisseurs
  Je veux que les documents déposés dans un dossier ou reçus par email soient pris en charge,
  une seule fois, dans les bornes fixées par le groupe

  Contexte:
    Étant donné le pack du groupe Exemple Industries
    Et le dossier surveillé de "exemple-france/bu-services"

  Scénario: Une facture déposée démarre son traitement
    Étant donné une facture PDF de 2 pages déposée sous le nom "facture-42.pdf"
    Quand on relève les sources de "exemple-france/bu-services"
    Alors la relève se termine avec le code 0
    Et "facture-42.pdf" est classé dans "traites"
    Et 1 traitement "document_recu" est en attente d'extraction pour "exemple-france/bu-services"
    Et le document est stocké sous le préfixe de "exemple-france/bu-services"

  @securite
  Scénario: Une même facture n'est traitée qu'une fois
    Étant donné une facture PDF de 2 pages déposée sous le nom "facture-42.pdf"
    Et on relève les sources de "exemple-france/bu-services"
    Et la même facture déposée à nouveau sous le nom "copie.pdf"
    Quand on relève les sources de "exemple-france/bu-services"
    Alors 1 traitement "document_recu" est en attente d'extraction pour "exemple-france/bu-services"
    Et l'audit contient un événement "documents.ingestion.doublon"

  @multi-bu
  Scénario: La même facture reçue par deux UO est traitée dans chacune
    Étant donné le dossier surveillé de "exemple-deutschland/bu-equipements"
    Et une facture PDF de 2 pages déposée pour "exemple-france/bu-services" et "exemple-deutschland/bu-equipements"
    Quand on relève les sources de "exemple-france/bu-services"
    Et on relève les sources de "exemple-deutschland/bu-equipements"
    Alors 1 traitement "document_recu" est en attente d'extraction pour "exemple-france/bu-services"
    Et 1 traitement "document_recu" est en attente d'extraction pour "exemple-deutschland/bu-equipements"

  @securite
  Plan du scénario: Un fichier hors bornes est refusé et mis à part
    Étant donné <fichier> déposé sous le nom "<nom>"
    Quand on relève les sources de "exemple-france/bu-services"
    Alors "<nom>" est classé dans "refuses"
    Et l'audit contient un refus pour la raison "<raison>"
    Et aucun traitement "document_recu" n'a démarré

    Exemples:
      | fichier                            | nom          | raison         |
      | un exécutable                      | facture.pdf  | type_non_admis |
      | une facture PDF de 80 pages        | longue.pdf   | pages          |
      | un PDF de 21 Mio                   | enorme.pdf   | taille         |

  Scénario: Au-delà du quota horaire, les documents attendent dans leur source
    Étant donné la source "depot" de "exemple-france/bu-services" limitée à 2 documents par heure
    Et 3 factures PDF différentes déposées
    Quand on relève les sources de "exemple-france/bu-services"
    Alors 2 traitements "document_recu" sont en attente d'extraction pour "exemple-france/bu-services"
    Et 1 fichier reste dans le dossier surveillé
    Et l'audit contient un événement "documents.ingestion.attente"

  Scénario: Une source injoignable n'empêche pas de relever les autres
    Étant donné une source "absente" de "exemple-france/bu-services" vers un dossier qui n'existe pas
    Et une facture PDF de 2 pages déposée sous le nom "facture-42.pdf"
    Quand on relève les sources de "exemple-france/bu-services"
    Alors la relève se termine avec le code 1
    Et "facture-42.pdf" est classé dans "traites"

  @multi-bu
  Scénario: Une BU ne peut pas assouplir la taille maximale du groupe
    Étant donné la surcharge "exemple-france/bu-services" fixe "products.documents.ingestion.max_size_mb" à 50
    Quand on valide le pack
    Alors le pack est refusé pour "products.documents.ingestion.max_size_mb"

  @securite @multi-bu
  Scénario: Une BU ne peut pas désigner un serveur de messagerie
    Étant donné la surcharge "exemple-france/bu-services" déclare une boîte IMAP vers "imap.pirate.test"
    Quand on valide le pack
    Alors le pack est refusé pour "products.documents.sources.boite.host"

  @securite @multi-bu
  Scénario: Une BU ne peut pas relever le dossier d'une autre UO
    Étant donné la surcharge "exemple-france/bu-services" fixe le dossier "depot" à "depot/exemple-deutschland/bu-equipements"
    Quand on valide le pack
    Alors le pack est refusé pour "products.documents.sources.depot.path"
    Et on relève les sources de "exemple-france/bu-services"
    Et la relève se termine avec le code 2
