# ADR-0017 — Lecture sans LLM des factures électroniques

- **Statut :** accepté
- **Date :** 2026-12-11
- **Contexte(s) métier concerné(s) :** `documents`, `socle.orchestration`

## Contexte
La réforme française (Factur-X, UBL, CII) et l'Allemagne (XRechnung) imposent des factures dont les données sont structurées. Les lire avec un LLM coûterait cher et serait moins exact que le XML lui-même (S15, [#29](https://github.com/mazy06/morphic-ai/issues/29)). Le XML vient de l'extérieur : il peut être piégé, et le PDF visible d'une Factur-X peut ne pas dire la même chose que son XML.

## Options étudiées
| Sujet | Option retenue | Écartée | Raison |
|---|---|---|---|
| Analyse XML | lxml, sans entités, DTD ni réseau, et refus préalable de tout `<!DOCTYPE` ou `<!ENTITY` (vérifié aussi après analyse, pour les encodages UTF-16) | defusedxml ; lecture par la bibliothèque factur-x | Déjà dépendance ; un XML de facture n'a jamais de DTD ; factur-x analyse sans ces garde-fous |
| Extraction du XML d'un PDF | pypdf, seule la pièce jointe nommée `factur-x.xml`, `zugferd-invoice.xml` ou `xrechnung.xml` | Toute pièce jointe XML | Une autre pièce jointe n'est pas la facture |
| Correspondance des champs | Chemins XPath fixes vers le modèle canonique, un jeu par syntaxe (CII, UBL) | Validation XSD ou Schematron à la réception | Coût et dépendances ; KoSIT reste un contrôle de CI du générateur (S10) |
| Format | Au contenu : racine CII ou UBL, identifiant de spécification XRechnung, PDF avec XML embarqué = Factur-X | Extension, type annoncé | Comme S14 : l'expéditeur contrôle l'extension |
| Type canonique | Code BT-3 (380, 384, 389 facture ; 381, 261 avoir) | Type déclaré par la source | Le document dit ce qu'il est |
| Cohérence PDF / XML | Numéro, date et total TTC du XML cherchés dans le texte pdfium du PDF, sous leurs formes française, allemande et ISO | Comparaison de tous les champs ; rendu et OCR | Les trois champs qui engagent le paiement ; sans rendu |
| Place dans le traitement | Étape produit du graphe générique du socle (`ProductStep`), qui choisit l'attente suivante | Graphe propre au produit ; commande séparée | Le socle reste ignorant des produits ; une facture électronique saute l'extraction (S16) |

## Décision
- Le graphe générique « enregistrer, puis attendre » accepte une étape produit facultative, appelée avec l'UO et les entrées gardées. Elle rend un résultat audité, des données conservées dans l'état du traitement, et l'attente suivante parmi celles déclarées (ou la fin). Une exception met le traitement en échec, état conservé, étape non auditée.
- `document_recu` devient : `enregistrement` → `lecture_electronique` → `attente_controles` (facture électronique complète, S17) ou `attente_extraction` (document ordinaire ou profil incomplet, S16), ou fin (XML non sûr).
- Le XML fait foi. Une Factur-X dont le PDF visible diffère du XML garde les données du XML, enregistre les champs en écart et ajoute la revue humaine `incoherence_pdf_xml`, toujours active (catalogue S13).
- Un profil incomplet (MINIMUM, BASIC WL) garde les champs lus et la liste des champs obligatoires manquants ; il part en extraction.
- L'audit `documents.lecture.<résultat>` nomme le format (`factur_x`, `cii`, `ubl`, `xrechnung`, `aucun`) ou `xml_non_sur`, la source et l'empreinte ; jamais les données de la facture.
- La taille minimale utile de l'ingestion (S14) ne vise plus que les images : les PDF texte et les XML de facture électronique pèsent souvent 2 à 8 Ko.

## Conséquences
- Positives : 100 % des champs canoniques exacts sur les 181 factures et avoirs électroniques du jeu `eti-standard`, sans appel LLM ; les étapes S16 et S17 se branchent sur les attentes existantes.
- Négatives ou risques : une facture électronique valide mais d'une syntaxe non couverte (ZUGFeRD 1, UBL sans `cac:LegalMonetaryTotal`) part en extraction ; la comparaison PDF / XML peut signaler à tort un PDF dont les montants sont écrits autrement (revue humaine, pas refus).
- Réversibilité : les adaptateurs restent derrière les ports `ElectronicInvoiceReader` et `PdfText` ; l'étape produit se retire de la racine de composition sans toucher au socle.
