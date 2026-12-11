# language: fr
@produit-a @noyau
Fonctionnalité: Extraire les données d'une pièce reçue

  Contexte:
    Étant donné le pack du groupe Exemple Industries
    Et le dossier surveillé de "exemple-france/bu-services"
    Et une facture PDF texte portant le numéro "F-42" déposée

  Scénario: Une facture extraite rejoint les contrôles avec ses preuves et son coût
    Étant donné une route sensible pour le traitement des factures
    Et des réponses rejouées qui classent et extraient la facture avec ses preuves
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le traitement du document est en attente de contrôles
    Et le numéro extrait est "F-42" et sa preuve pointe vers la page 1
    Et le coût de la classification et de l'extraction est imputé au document

  @securite
  Scénario: Un montant obligatoire dont la preuve ne correspond pas au PDF est bloqué
    Étant donné une route sensible pour le traitement des factures
    Et des réponses rejouées qui inventent le total TTC
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le document est signalé pour le motif "champs_invalides"
    Et le coût de la classification et de l'extraction est imputé au document

  @securite @multi-bu
  Scénario: Un champ obligatoire du schéma effectif manque
    Étant donné une route sensible pour le traitement des factures
    Et une référence de commande obligatoire dans la BU Services
    Et des réponses rejouées qui classent et extraient la facture avec ses preuves
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le document est signalé pour le motif "champs_invalides"

  @securite
  Scénario: L'absence de route sensible bloque tout appel au fournisseur
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le document est signalé pour le motif "routage_refuse"
    Et aucun appel n'est envoyé au fournisseur

  Scénario: Un fichier déjà traité conserve son résultat sans nouvel appel
    Étant donné une route sensible pour le traitement des factures
    Et des réponses rejouées qui classent et extraient la facture avec ses preuves
    Quand on relève les sources de "exemple-france/bu-services"
    Et on reçoit et relève à nouveau la même facture
    Alors le traitement du document est en attente de contrôles
    Et le numéro extrait est "F-42" et sa preuve pointe vers la page 1
    Et le coût de la classification et de l'extraction est imputé au document

  @multi-bu
  Scénario: La même pièce suit la route locale de l'entité allemande
    Étant donné le dossier surveillé de "exemple-deutschland/bu-equipements"
    Et la même facture déposée dans l'entité allemande
    Et des réponses rejouées qui classent et extraient la facture avec ses preuves
    Quand on relève les sources de "exemple-deutschland/bu-equipements"
    Alors le traitement du document est en attente de contrôles
    Et les deux appels passent par le modèle local de l'entité allemande

  Scénario: Une facture scannée rejoint les contrôles avec des preuves sur le PDF original
    Étant donné une route sensible pour le traitement des factures
    Et une facture PDF scannée sans couche texte
    Et un résultat OCR rejoué pour la page scannée
    Et des réponses rejouées qui classent et extraient la facture avec ses preuves
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le traitement du document est en attente de contrôles
    Et le numéro extrait est "F-42" et sa preuve pointe vers la page 1

  Scénario: L'OCR d'un PDF mixte conserve les numéros de page de l'original
    Étant donné une route sensible pour le traitement des factures
    Et une facture PDF scannée précédée d'une page de texte
    Et un résultat OCR rejoué pour la page scannée
    Et des réponses rejouées qui placent les preuves de la facture en page 2
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le traitement du document est en attente de contrôles
    Et le numéro extrait est "F-42" et sa preuve pointe vers la page 2
    Et seule la page scannée a été envoyée à l'OCR local

  Scénario: Un délai OCR dépassé bloque les appels au fournisseur
    Étant donné une route sensible pour le traitement des factures
    Et une facture PDF scannée sans couche texte
    Et un OCR local qui dépasse son délai
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le document est signalé pour le motif "ocr_delai_depasse"
    Et aucun appel n'est envoyé au fournisseur

  Plan du scénario: L'OCR d'une image reçue seule localise les champs en pixels
    Étant donné une route sensible pour le traitement des factures
    Et une facture scannée déposée en "<format>"
    Et un résultat OCR rejoué pour la page scannée
    Et des réponses rejouées qui classent et extraient la facture avec ses preuves
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le traitement du document est en attente de contrôles
    Et la preuve du numéro est située en pixels sur l'image originale

    Exemples:
      | format |
      | PNG    |
      | JPEG   |
      | TIFF   |

  Scénario: Une Factur-X incomplète complète sa TVA sans remplacer son total XML
    Étant donné une route sensible pour le traitement des factures
    Et une Factur-X dont le XML n'indique pas la TVA et dont le PDF affiche un autre total
    Et une réponse rejouée qui complète la TVA mais propose aussi le total du PDF
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le traitement du document est en attente de contrôles
    Et le complément conserve le type, les valeurs et la revue issus du XML
    Et seul un appel d'extraction a été envoyé au modèle

  Scénario: Une Factur-X dont le complément n'est pas prouvable conserve un résultat partiel
    Étant donné une route sensible pour le traitement des factures
    Et une Factur-X dont le XML n'indique pas la TVA et dont le PDF affiche un autre total
    Et une réponse rejouée dont la TVA ne correspond pas au PDF
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le document est signalé pour le motif "champs_invalides"
    Et la valeur XML est conservée dans un résultat partiel avec sa revue

  Scénario: Un PDF ambigu ne peut pas compléter une Factur-X
    Étant donné une route sensible pour le traitement des factures
    Et une Factur-X dont le XML n'indique pas la TVA et dont le PDF affiche un autre total
    Et une réponse rejouée qui signale plusieurs pièces possibles
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le document est signalé pour le motif "piece_unique_non_etablie"
    Et la valeur XML est conservée dans un résultat partiel avec sa revue

  Scénario: Un XML incomplet seul attend une reprise sans appel au fournisseur
    Étant donné une route sensible pour le traitement des factures
    Et la facture électronique incomplète déposée sans PDF
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le document est signalé pour le motif "sans_source_visuelle"
    Et aucun appel n'est envoyé au fournisseur

  Scénario: Deux factures distinctes deviennent deux pièces référencées dans le PDF original
    Étant donné une route sensible pour le traitement des factures
    Et un lot PDF de deux factures séparées par une page de garde
    Et un découpage rejoué avec des preuves propres à chaque facture
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le traitement du document est en attente de contrôles
    Et les deux pièces et la page de garde gardent leur position dans le PDF original
    Et chaque pièce est consultable sur sa plage dans le PDF conservé
    Et la relève du même lot conserve les références sans nouvel appel au modèle

  Plan du scénario: Un découpage ambigu ne publie aucune pièce
    Étant donné une route sensible pour le traitement des factures
    Et un lot PDF de deux factures séparées par une page de garde
    Et un découpage rejoué "<motif>"
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le lot reste en attente de revue avec son original
    Et la classification est le seul appel envoyé au modèle

    Exemples:
      | motif                   |
      | déclaré ambigu          |
      | avec plages superposées |
      | avec une page oubliée   |
      | avec une ancre absente  |

  Scénario: Deux factures sur la même page restent groupées pour relecture
    Étant donné une route sensible pour le traitement des factures
    Et deux factures affichées sur une seule page
    Et un découpage rejoué qui attribue la même page aux deux factures
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le lot reste en attente de revue avec son original
    Et la classification est le seul appel envoyé au modèle

  Scénario: Une citation d'une autre pièce ne peut pas justifier un champ obligatoire
    Étant donné une route sensible pour le traitement des factures
    Et un lot PDF de deux factures séparées par une page de garde
    Et un découpage rejoué dont le montant de la seconde pièce cite la première
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le document est signalé pour le motif "champs_invalides"
    Et aucune pièce du lot n'est publiée

  Scénario: Deux reprises simultanées du même lot réutilisent un seul résultat
    Étant donné une route sensible pour le traitement des factures
    Et un lot PDF de deux factures séparées par une page de garde blanche
    Et un découpage rejoué avec des preuves propres à chaque facture
    Quand deux travailleurs traitent simultanément le même lot
    Alors le traitement du document est en attente de contrôles
    Et les deux pièces et la page de garde gardent leur position dans le PDF original

  Scénario: Un repère approuvé de la même unité aide à compléter une Factur-X
    Étant donné une route sensible pour le traitement des factures
    Et une Factur-X incomplète du fournisseur de démonstration déposée dans "exemple-france/bu-services"
    Et une réponse rejouée qui complète la TVA mais propose aussi le total du PDF
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le traitement du document est en attente de contrôles
    Et seul le repère approuvé de cette unité est transmis et sa référence est conservée

  Scénario: Une unité sœur ne reçoit aucun exemple pour le même fournisseur
    Étant donné le dossier surveillé de "exemple-france/bu-equipements"
    Et une route sensible pour le traitement des factures dans "exemple-france/bu-equipements"
    Et une Factur-X incomplète du fournisseur de démonstration déposée dans "exemple-france/bu-equipements"
    Et une réponse rejouée qui complète la TVA mais propose aussi le total du PDF
    Quand on relève les sources de "exemple-france/bu-equipements"
    Alors le traitement du document est en attente de contrôles
    Et aucun exemple de mémoire n'accompagne l'extraction

  Plan du scénario: L'extraction se poursuit sans mémoire si la source ne permet pas de la consulter
    Étant donné une route sensible pour le traitement des factures
    Et une Factur-X incomplète du fournisseur de démonstration déposée dans "exemple-france/bu-services"
    Et la mémoire ne peut pas être consultée car "<condition>"
    Et une réponse rejouée qui complète la TVA mais propose aussi le total du PDF
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le traitement du document est en attente de contrôles
    Et aucun exemple de mémoire n'accompagne l'extraction

    Exemples:
      | condition                               |
      | un fournisseur non confirmé sur le PDF |
      | un fournisseur XML ambigu               |
      | un instantané de mémoire illisible      |

  Scénario: Une route sensible refusée empêche tout envoi d'exemple
    Étant donné une Factur-X incomplète du fournisseur de démonstration déposée dans "exemple-france/bu-services"
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le document est signalé pour le motif "routage_refuse"
    Et aucun appel n'est envoyé au fournisseur
    Et aucune utilisation de la mémoire n'est enregistrée

  Scénario: Un repère de la mémoire ne justifie pas une TVA absente de la pièce
    Étant donné une route sensible pour le traitement des factures
    Et une Factur-X incomplète du fournisseur de démonstration déposée dans "exemple-france/bu-services"
    Et une réponse rejouée dont la TVA ne correspond pas au PDF
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le document est signalé pour le motif "champs_invalides"
    Et seul le repère approuvé de cette unité est transmis et sa référence est conservée
