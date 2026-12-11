# language: fr
@noyau @produit-a
Fonctionnalité: Lecture sans LLM des factures électroniques Factur-X, UBL, CII et XRechnung
  Afin d'obtenir des données exactes sans coût LLM
  En tant que comptable fournisseurs
  Je veux que les factures électroniques structurées soient lues directement

  Contexte:
    Étant donné le pack du groupe Exemple Industries
    Et le dossier surveillé de "exemple-france/bu-services"

  Plan du scénario: Une facture électronique complète passe aux contrôles
    Étant donné une facture électronique "<format>" du générateur déposée
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le traitement du document est en attente de contrôles
    Et l'audit contient la lecture "lue" au format "<code>"

    Exemples:
      | format    | code      |
      | factur-x  | factur_x  |
      | cii       | cii       |
      | ubl       | ubl       |
      | xrechnung | xrechnung |

  Scénario: Un avoir électronique est lu comme un avoir
    Étant donné un avoir électronique "ubl" du générateur déposé
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le traitement du document est en attente de contrôles
    Et l'audit contient la lecture "lue" au format "ubl"

  @securite
  Scénario: Une Factur-X dont le PDF visible diffère du XML impose une revue humaine
    Étant donné une Factur-X dont le PDF visible est celui d'une autre facture
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le traitement du document est en attente de contrôles
    Et l'audit contient la lecture "incoherente" au format "factur_x"
    Et le traitement porte la revue humaine "incoherence_pdf_xml"

  Scénario: Un PDF ordinaire reste en attente d'extraction
    Étant donné une facture PDF ordinaire du générateur déposée
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le traitement du document est en attente d'extraction
    Et l'audit contient la lecture "non_electronique" au format "aucun"

  @securite
  Scénario: Un XML piégé est refusé sans être lu
    Étant donné un XML de facture qui déclare une entité externe vers "/etc/passwd"
    Quand on relève les sources de "exemple-france/bu-services"
    Alors le traitement du document est terminé sans attente
    Et l'audit contient la lecture "refuse" au format "xml_non_sur"
    Et l'audit ne contient pas "root:"
