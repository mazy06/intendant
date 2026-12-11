# ADR-0019 — Extraction structurée des PDF texte

- **Statut** — Accepté pour la première tranche de S16
- **Date** — 2026-12-11
- **Contextes** — `documents`, `socle.orchestration`
- **Précise** — [ADR-0015](0015-types-de-document-declares-dans-le-pack.md) et [ADR-0017](0017-lecture-des-factures-electroniques.md)

## Contexte

Les PDF texte ordinaires s'arrêtent à `attente_extraction` après la lecture électronique. La première tranche de [S16](https://github.com/mazy06/intendant/issues/30) doit les transmettre aux contrôles avec des valeurs structurées, la position des preuves et le coût réel de l'extraction.

## Options étudiées

| Choix | Option retenue | Raison |
|---|---|---|
| Position | Citation textuelle et page proposées, boîte calculée par PDFium | La géométrie vient du PDF d'origine et se vérifie localement. |
| Sortie | JSON de la passerelle, validation locale avec le schéma S13 | Le contrat reste identique pour les modèles locaux et hébergés. |
| Orchestration | Une seconde étape produit facultative du graphe d'attente | La lecture électronique et l'extraction ont chacune leur état et leur audit. Les noms d'attente persistés restent utilisables. |

## Décision

- Une facture électronique complète rejoint `attente_controles` immédiatement. Un PDF ordinaire et lu comme une pièce unique y arrive après deux appels à la passerelle, classification puis extraction. Le PDF ne peut suggérer ni la route ni le catalogue. Chaque appel exige la route sensible de l'UO et réserve son budget avant l'envoi.
- Le texte des pages et le catalogue ou le schéma sont sérialisés dans les données du prompt. Le modèle propose des citations, des scores et des valeurs. Le produit vérifie les citations sur la page source et la compatibilité des valeurs avec le texte cité, puis applique le JSON Schema effectif. Un champ obligatoire invalide déclenche un motif de revue. Les scores ne déclenchent aucune validation.
- Les boîtes sont calculées en points PDF, avec une origine haut-gauche, à partir de la page recadrée et affichée selon sa rotation. L'adaptateur refuse les correspondances ambiguës et les fragments numériques. Le texte en mode invisible et le texte rempli en blanc pur ou transparent ne constituent pas une preuve. Cette vérification conservatrice travaille sur la couche texte du PDF.
- Les appels sont bornés par 100 pages, 40 000 caractères PDFium, 96 000 octets de données par requête et 256 ou 8 192 jetons de réponse selon la tâche. Un dépassement renvoie un motif explicite. Une réponse JSON non finie, trop imbriquée ou contenant des clés répétées est rejetée. Les plafonds d'ingestion du pack s'appliquent en amont. L'original est conservé sans transformation.
- Le traitement persiste les valeurs validées, les positions, les scores et la somme des coûts des réponses facturées, y compris les réponses rejetées. Les audits et traces excluent le texte, les citations et les réponses brutes. L'ingestion déduplique par empreinte dans l'UO et une reprise depuis l'attente de contrôles réutilise le résultat persisté.

## Conséquences

La vérification locale établit une présence dans la source et une position. La mesure de la qualité métier du classement, du rattachement des preuves et de la confiance nécessite une évaluation sur des réponses de modèles. Le rejeu S11 couvre le comportement déterministe de l'application avec des réponses enregistrées.

## Extension S16 — OCR des PDF scannés et mixtes

- Une page avec une couche texte exploitable reste lue par PDFium. Pour une page sans texte visible, PDFium produit une image en niveaux de gris à 200 ppp. Tesseract la lit localement en anglais, français et allemand. Les boîtes des mots du TSV sont ramenées en points dans la page affichée. Une citation peut couvrir plusieurs mots d'une même ligne. Une correspondance ambiguë, une boîte hors page ou un fragment de montant est écarté.
- Le rendu OCR est limité à 8 pages par document, 6 millions de pixels par page et 24 millions de pixels au total. Le processus Tesseract utilise un fil d'exécution, au plus 8 secondes par page, dans une fenêtre de 30 secondes pour l'ensemble. Le TSV est vérifié sous une limite de 1 Mo par page. Les limites de la première tranche continuent de s'appliquer.
- Un délai dépassé, une sortie invalide, une page illisible ou un moteur indisponible laisse la pièce en attente d'extraction avec un motif stable. Les appels LLM commencent après la lecture de toutes les pages. Le conteneur installe Tesseract et les trois modèles. Hors conteneur, le binaire et les modèles doivent être installés pour traiter les scans.
- La relève applique aussi cet OCR aux PNG, JPEG et TIFF admis par S14. Les dimensions sont vérifiées avant le décodage des pixels. Chaque feuillet TIFF est traité dans l'ordre. Les zones sont exprimées en pixels de l'image d'origine, dont la transparence est composée sur fond blanc pour l'OCR. Les PNG animés sont bloqués avec un motif explicite.

## Extension S16 — Complément Factur-X

- L'étape d'extraction reçoit le résultat précédent depuis le traitement persistant. Une Factur-X incomplète conserve le type établi dans le catalogue et les valeurs XML. Un appel de complément propose des champs manquants et confirme qu'il s'agit d'une pièce unique. Le modèle reçoit le texte visible et les noms des champs connus. L'application vérifie les citations, ignore toute proposition de remplacement et valide le résultat combiné contre le schéma effectif de l'UO.
- Les valeurs XML conservent leur origine. Une position PDF est ajoutée pour une valeur scalaire lorsqu'une citation visuelle unique permet de la retrouver. La revue d'incohérence déjà déclenchée est conservée. En cas de blocage, les valeurs XML et leurs preuves restent dans un résultat partiel distinct des données validées.
- Une facture électronique complète rejoint directement l'attente de contrôles. Un XML incomplet seul attend une reprise avec le motif `sans_source_visuelle`. Une Factur-X incomplète dont le PDF ne peut être reconnu comme pièce unique conserve le résultat XML partiel et part en revue du lot.

## Extension S16 — Lots PDF

- La classification d'un PDF ordinaire peut proposer jusqu'à huit pièces. La réponse de classification multipage est limitée à 2 048 jetons. Chaque plage est contiguë et porte ses numéros de page d'origine. Le plan doit expliquer toutes les pages dans l'ordre, y compris les plages hors pièce. Une page blanche est conservée à son rang. Chaque pièce commence par une citation visible de son numéro. Les numéros doivent être distincts dans le lot et confirmés par l'extraction.
- Chaque appel d'extraction reçoit uniquement les pages de sa pièce. Le schéma effectif de l'UO et les preuves sont vérifiés par pièce, dans les limites de sa plage. Le résultat est publié en un checkpoint après validation de toutes les pièces. Il conserve le coût cumulé et le PDF original, stocké une seule fois.
- L'identifiant d'une pièce découle de l'UO, de l'empreinte du PDF parent et de sa plage. Le worker retrouve le traitement parent par l'UO et l'empreinte. Une demande concurrente attend le verrou SQLite ou PostgreSQL, puis réutilise le résultat déjà enregistré.
- Une plage manquante, un chevauchement, une ancre non confirmée ou une ambiguïté déclarée met le parent en `attente_revue_lot`. « Pièces reçues » conserve l'accès au document entier. Pour les lots découpés, chaque ligne ouvre sa plage dans l'aperçu et l'original entier reste consultable. La pagination est calculée par dépôt, de sorte que les pièces d'un même lot restent sur une seule page de résultats.

## Extension S16 — Mémoire fournisseur en lecture seule

- L'adaptateur ouvre l'instantané `memoire-fournisseurs/<uo>/exemples.json` dans le pack. Le groupe utilise le dossier réservé `_groupe`. L'instantané et chaque correction portent leur UO exacte, sans héritage. Un fichier absent, illisible ou hors limite est ignoré. Une référence dupliquée ou retirée est écartée. La révocation prend effet lors de la prochaine extraction à la lecture de l'instantané mis à jour.
- Une Factur-X incomplète peut consulter cette mémoire si un seul vendeur et un seul numéro de TVA normalisable en France ou en Allemagne ont été lus dans sa seule pièce jointe électronique reconnue. Le numéro doit aussi être localisable dans le PDF, et le numéro de facture et la date ne doivent pas contredire le XML. La recherche porte sur le fournisseur, le type effectif et les champs encore absents. Sans cette identification, l'extraction poursuit son parcours habituel.
- L'adaptateur retient au plus trois corrections approuvées dans un instantané de 128 Kio maximum. Chaque correction contient un champ, une zone issue d'une liste fermée et une référence opaque. Le modèle reçoit le champ et sa zone via la route sensible de l'UO. Le contrôle des preuves s'applique exclusivement à la pièce courante. Le journal d'audit et le résultat associent les références à l'extraction.
- S16 lit les instantanés livrés dans le pack et la démo fournit des données fictives. Les corrections humaines et leurs motifs alimenteront la mémoire en S18. Les PDF sans identité fournisseur établie attendent le rapprochement de S17 pour bénéficier des exemples.
