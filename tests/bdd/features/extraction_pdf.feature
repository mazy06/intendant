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
