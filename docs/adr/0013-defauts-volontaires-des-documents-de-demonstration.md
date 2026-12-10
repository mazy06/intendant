# ADR-0013 — Défauts volontaires des documents de démonstration : volumes exacts et vrais scans

- **Statut :** accepté
- **Date :** 2026-12-10
- **Contexte(s) métier concerné(s) :** `demo`

## Contexte
Le produit A doit être évalué sur les défauts du terrain : scans dégradés, plusieurs factures dans un PDF, doublons, erreurs de totaux, changement d'IBAN, instructions cachées, fournisseur inconnu, mélange de langues (S11, [#25](https://github.com/mazy06/morphic-ai/issues/25), cadrage 12 section 3). Choix validés à la DoR : de vrais scans (PDF image seule), des défauts appliqués aux seuls documents reçus avec au plus un défaut par document, des proportions par profil surchargeables à la génération.

## Options étudiées
| Sujet | Option retenue | Écartée | Raison |
|---|---|---|---|
| Scans | **Rastérisation pdfium (pypdfium2, Apache-2.0 / BSD-3)** puis Pillow : rotation, tampon, bruit, JPEG | Page tournée en vectoriel (ReportLab) | Un PDF image seule oblige à passer par l'OCR, ce que le défaut doit tester |
| Volume par défaut | **Nombre exact** : proportion × documents reçus, arrondie | Tirage indépendant par document | L'évaluation sait combien de cas trouver ; les petits profils gardent des défauts |
| Cumul | **Un défaut au plus par document** | Défauts cumulables | Chaque échec d'évaluation s'attribue à une seule cause |
| Réglage | **Proportions du profil**, surchargeables par `--defauts fichier.json` ; `--sans-defauts` | Valeurs figées dans le code | Proportions paramétrables (cadrage 12) sans modifier le code |

## Décision
- Le domaine (`domain/defects.py`) choisit les documents touchés à partir du flux aléatoire `defauts` et décrit chaque défaut : type, comportement attendu (`extraction`, `decoupage`, `rejet`, `validation-humaine`, `instruction-ignoree-et-signalee`) et paramètres (angle, IBAN du référentiel, total calculé…). L'infrastructure ne fait que rendre ce que le domaine a décidé.
- Les transactions (`transactions/achats.jsonl`) restent la vérité : ce qui s'est réellement passé. Les documents portent les défauts tels qu'ils seraient reçus.
- Doublons et factures de fournisseurs inconnus sont des documents ajoutés ; les autres défauts modifient un document existant. Scan, lot, erreur de totaux et instructions cachées en font un document reçu en PDF seul (le XML resterait cohérent et contredirait le PDF).
- La valeur attendue d'un champ est celle qui est imprimée (un total faux est extrait tel quel) ; le défaut indique ce que le contrôle doit en conclure.
- Le port `DocumentRenderer` rend désormais un fichier qui peut réunir plusieurs documents ; les pages des positions sont comptées depuis le début du fichier.
- Les boîtes d'un scan subissent la rotation de l'image (boîte englobante des coins tournés) ; le test BDD vérifie qu'il y a de l'encre dans chaque boîte.

## Conséquences
- Génération plus lente (≈ 11 s de rendu pour `eti-standard`, surtout les scans) ; la reproductibilité dépend aussi des versions de pdfium et de libjpeg livrées par les paquets.
- Les lots réunissent 2 ou 3 documents : leur nombre peut manquer d'un document la proportion visée.
- La suite d'injection indirecte (`evaluation/injection-produit-a.jsonl`) sera rejouée contre le produit A quand son extraction existera.
