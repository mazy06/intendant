# ADR-0012 — Documents d'achat de démonstration : PDF positionnés et factures électroniques validées par KoSIT

- **Statut :** accepté
- **Date :** 2026-12-10
- **Contexte(s) métier concerné(s) :** `demo`

## Contexte
Le produit A (documents) doit être évalué sur des factures dont la valeur et la position de chaque champ sont connues sans annotation manuelle (S10, [#24](https://github.com/mazy06/morphic-ai/issues/24)). Les factures électroniques (Factur-X, CII, UBL, XRechnung) doivent être réellement conformes : un fichier faux ferait passer pour une erreur d'extraction ce qui est une erreur de génération. Choix validés à la DoR : environ 600 documents pour `eti-standard` ; validation XSD à la génération et validation complète par le validateur officiel KoSIT en CI.

## Options étudiées
| Sujet | Option retenue | Écartée | Raison |
|---|---|---|---|
| Rendu PDF | **ReportLab** (BSD), dessin au canevas | fpdf2 (LGPL), HTML → PDF | Chaque champ est un appel de texte dont la boîte se calcule avec les métriques de la police : vérité terrain exacte par construction ; sortie invariante |
| XML EN 16931 | **factur-x** (BSD) : CII, UBL, Factur-X | drafthorse (CII seul), XML écrit à la main | Une bibliothèque pour les quatre formats, avec validation XSD intégrée |
| Validation métier | **KoSIT 1.6.3 + configuration XRechnung 3.0.2** en conteneur Java, en CI | Schematron via saxonche (licence non publiée), XSD seul | Validateur de référence : schéma, Schematron EN 16931 (CII, UBL) et CIUS XRechnung |

## Décision
- Les montants et le texte affiché viennent du domaine (`documents.py`) ; le rendu (infrastructure) dessine ce texte et rapporte la boîte en points PDF, origine en haut à gauche. Le test BDD relit chaque PDF et retrouve chaque champ à sa position.
- Un style constant par fournisseur (mise en page, format électronique, série de numéros), tiré une fois du flux `achats` : l'évaluation peut se faire par fournisseur.
- XRechnung = UBL EN 16931 dont l'identifiant de spécification (BT-24) est remplacé, avec l'adresse électronique, le contact et le processus métier (BT-23) qu'exige la CIUS.
- Factur-X horodate le PDF à l'heure courante : l'horodatage est fixé à la date de la facture pendant l'assemblage (fonctions internes, version de factur-x bornée `<8`), pour des fichiers identiques octet pour octet.
- `make einvoices` génère `eti-standard` et valide toutes les factures électroniques (XML embarqués des Factur-X compris) ; l'étape bloque la CI. Validateur, configuration et image Java figés par empreinte SHA-256.
- Une régénération dans le même dossier supprime les fichiers de la génération précédente qu'elle ne produit plus, seulement s'ils sont listés par l'ancien manifeste et situés dans le dossier.

## Conséquences
- Le Factur-X n'est pas PDF/A-3 conforme (polices standard non embarquées, pas de profil ICC) : suffisant pour l'extraction, insuffisant pour un contrôle veraPDF (dette).
- Monter de version factur-x impose de vérifier l'horodatage figé (test de reproductibilité).
- S11 (défauts volontaires) partira de ces documents et de leur vérité terrain ; S12 injectera les transactions de `transactions/achats.jsonl` dans les ERP.
