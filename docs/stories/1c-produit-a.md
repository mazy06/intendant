# Bloc 1c — Produit A, factures

Stories du bloc 1c de la [roadmap](../../cadrage/10-roadmap.md). Spécification : [fiche produit A](../../cadrage/03-produit-documents.md).

| Story | Titre | Contexte | Estimation | Dépend de | Issue |
|---|---|---|---|---|---|
| S13 | Type de document déclaré dans le pack : schéma, contrôles, seuils, action, circuit | `documents` | 2 j | S1, S2 | [#27](https://github.com/mazy06/intendant/issues/27) |
| S14 | Ingestion depuis un dossier surveillé et une boîte email | `documents` | 3 j | S13, S6 | [#28](https://github.com/mazy06/intendant/issues/28) |
| S15 | Lecture sans LLM des factures électroniques Factur-X, UBL, CII et XRechnung | `documents` | 3 j | S13, S10, S14 | [#29](https://github.com/mazy06/intendant/issues/29) |
| S16 | Extraction structurée des PDF et scans, confiance et position par champ | `documents` | 4 j hors mémoire, découpage proposé | S5, S6, S10, S11, S13, S14, S15 | [#30](https://github.com/mazy06/intendant/issues/30) |

---

## [S13] Type de document déclaré dans le pack

**En tant qu'** administrateur de BU
**je veux** déclarer un type de document (champs, contrôles, seuils, action cible, circuit de validation) dans le pack
**afin d'** ajouter ou adapter un type sans modifier le code.

**Produit / contexte :** A. Documents / `documents` (nouveau contexte) — **Issue :** [#27](https://github.com/mazy06/intendant/issues/27)
**UO concernées :** toutes. Les types du produit sont surchargeables par UO selon les règles de fusion de S1 ; seuils, plafonds, contrôles et revues humaines obligatoires ne s'assouplissent jamais sous le groupe.
**Indicateur de la fiche produit :** critère du noyau « 3 BU traitées sans modification de code ».

### Décisions de la DoR (2026-12-11)
1. Un type se déclare **dans la configuration**, sous `products.documents.types.<nom>`, dans `pack.yaml` et les surcharges d'UO : il réutilise la fusion (S1) et la validation par JSON Schema (S2). La politique de fusion accepte un joker d'un segment (`products.documents.types.*.max_auto_amount`).
2. Les contrôles forment un **catalogue nommé et fermé**, codé par le produit (`totaux_coherents`, `format_siren`, `format_tva_intracom`, `format_iban`, `date_valide`, `doublon`). Un type les compose par nom ; un contrôle vraiment nouveau demande du code.
3. Les champs d'un type se décrivent en **JSON Schema** (draft 2020-12), vérifié au chargement du pack. Il servira de sortie structurée à l'extraction (S16).
4. Le circuit de validation se déclare en **paliers par montant** : jusqu'à tel montant, tels rôles dans l'ordre. Son exécution relève de S18.

### Critères d'acceptation (validés à la DoR, 2026-12-11)
- Les types `facture`, `avoir` et `bon_de_commande` sont livrés avec le produit (valeurs par défaut) et surchargeables par UO selon les règles de fusion de S1.
- Un nouveau type ajouté au pack de démonstration apparaît dans le catalogue de l'UO, et un document conforme à son schéma est accepté, sans changement de code (test).
- Une surcharge qui assouplit une règle de sécurité d'un type rend `intendant pack validate` en échec (code 1), avec le fichier, le paramètre et la raison : seuil abaissé, plafond relevé, contrôle retiré, revue humaine obligatoire retirée.
- La règle fixe du produit « un changement d'IBAN passe toujours par un humain » s'impose à tout type, y compris au niveau du groupe.
- `intendant documents types <pack> --ou <UO>` affiche les types effectifs de l'UO et l'origine de chaque valeur ; `intendant documents check` vérifie un document JSON contre son type (code 1 s'il n'est pas conforme, champ nommé, valeur jamais recopiée).
- Le modèle canonique de la facture (noyau partagé) est documenté.

### Règles et exemples
| Règle | Exemple | Résultat |
|---|---|---|
| Plancher par type | groupe `facture.auto_validate_threshold: 0.95`, BU `0.90` | pack invalide |
| Plafond par type | groupe `facture.max_auto_amount: 5000`, entité DE `2000` | `2000` accepté |
| Contrôles : ajout seulement | BU ajoute `format_iban` | accepté |
| Contrôle retiré | BU `controls: {$replace: [totaux_coherents]}` | pack invalide |
| Revue humaine obligatoire retirée | BU retire `fournisseur_inconnu` | pack invalide |
| Règle fixe IBAN | le groupe déclare `human_review_always: {$replace: [fournisseur_inconnu]}` | pack invalide, même au niveau du groupe |
| Contrôle inconnu | `controls: [verifier_tout]` | pack invalide : valeurs permises listées |
| Champ obligatoire retiré | BU retire `montant_ttc` de `fields.required` | pack invalide |
| Type au-delà du plafond de l'UO | BU déclare un type avec `max_auto_amount: 100000`, UO à 5000 | pack invalide |
| Référence externe | `$ref`, `$dynamicRef` vers une URL, `$id` | pack invalide ; jamais récupérée |
| Schéma de champs invalide | `fields: {type: objet}` | pack invalide : JSON Schema incorrect |
| Paliers | `[{up_to: 1000, roles: [comptable]}, {up_to: 500, …}]` | pack invalide : paliers croissants attendus |
| Dernier palier | aucun palier sans `up_to` | pack invalide : un palier final sans limite est requis |
| Type canonique | `canonical: facture` sans champ `numero` | pack invalide : champ canonique manquant |
| Nouveau type | `note_de_frais` ajouté au pack de démo | visible dans le catalogue, document conforme accepté |
| Document non conforme | `note_de_frais` sans `montant_ttc` | refusé, champ nommé |

### Paramètres et règles de fusion
Sous `products.documents.types.<nom>` :

| Paramètre | Défaut (facture) | Fusion |
|---|---|---|
| `label` | « Facture fournisseur » | `plus_bas_l_emporte` |
| `canonical` | `facture` | `plus_bas_l_emporte` |
| `fields` (JSON Schema) | schéma de la facture canonique | `plus_bas_l_emporte`, feuille par feuille ; `fields.required` en `ensemble_croissant` |
| `controls` | `[totaux_coherents, date_valide, doublon]` | `ensemble_croissant` |
| `human_review_always` | `[changement_iban, fournisseur_inconnu]` | `ensemble_croissant` + règle fixe `changement_iban` |
| `auto_validate_threshold` | 1.0 | `plancher` |
| `max_auto_amount` | 0 | `plafond` |
| `action` | `brouillon_erp` | `plus_bas_l_emporte` |
| `approval` (paliers) | `[{roles: [comptable]}]` | `plus_bas_l_emporte` |

Les paramètres `products.documents.auto_validate_threshold`, `max_auto_amount` et `approval_chain` existants restent en place : ils servent aujourd'hui à l'orchestration (S6). Leur reprise par type est une dette (voir plus bas).

### Hors périmètre
Type « contrat » (étape 6). Exécution des contrôles (S17), du circuit (S18) et de l'action (S19). Classification d'un document reçu (S16).

### Sécurité (STRIDE)
- **Élévation de privilège / altération :** une BU qui abaisse un seuil, relève un plafond, retire un contrôle ou une revue humaine obligatoire. Contrôle : stratégies de fusion par joker, pack invalide, testé.
- **Altération :** un groupe qui retire la revue humaine d'un changement d'IBAN. Contrôle : règle fixe du produit vérifiée sur la configuration effective de chaque UO, groupe compris.
- **Altération :** un contrôle inventé qui exécuterait du code. Contrôle : catalogue fermé (enum du schéma), pas de langage d'expression.
- **Déni de service :** un schéma de champs pathologique. Contrôle : JSON Schema vérifié au chargement ; pas de `$ref` distant (référence externe refusée).

### Données de test
Pack `packs/exemple-groupe/` : nouveau type `note_de_frais` au niveau du groupe, plafond de facture plus strict pour l'entité allemande. Builders de test.

### Mesure
100 % des assouplissements de la table ci-dessus rejetés.

### Estimation
2 jours.

### Hypothèses prises (à confirmer)
1. « Traité sans changement de code » se vérifie, dans S13, par le catalogue de l'UO et l'acceptation d'un document conforme au schéma : le traitement complet arrive avec S16 à S19.
2. Les noms de champs suivent `^[a-z][a-z0-9_]*$` : ils servent de segments de chemin dans la fusion.
3. Le circuit de validation reste une décision de la BU (`plus_bas_l_emporte`) : c'est la validation automatique (seuil, plafond) qui est encadrée.
4. Les règles propres au contexte `documents` sont vérifiées par `intendant pack validate` via un port de règles de pack déclaré par `organisation` et branché dans la racine de composition.

---

## [S14] Ingestion depuis un dossier surveillé et une boîte email

**En tant que** comptable fournisseurs
**je veux** que les factures déposées dans un dossier ou reçues par email soient prises en charge automatiquement
**afin de** ne plus les saisir à la main.

**Produit / contexte :** A. Documents / `documents` — **Issue :** [#28](https://github.com/mazy06/intendant/issues/28)
**UO concernées :** toutes. Chaque UO déclare ses sources ; les limites (taille, pages, quota) sont des plafonds du groupe qu'une UO peut durcir, jamais assouplir.
**Indicateur de la fiche produit :** démo bout en bout « email reçu → brouillon dans l'ERP en moins d'une minute » (le début de la chaîne).

### Décisions de la DoR (2026-12-11)
1. Les documents admis sont stockés dans un **stockage objet S3** (MinIO dans compose), derrière un port ; un adaptateur disque sert la CLI sans Docker et les tests.
2. La boîte email est testée contre un **vrai serveur IMAP en conteneur** (GreenMail, profil `documents` de compose), comme Odoo et ERPNext en S12.
3. Les quotas se comptent **par heure**, par source et par UO.
4. Chaque document admis démarre un **traitement minimal** `document_recu` (WorkflowRunner, S6) : enregistrement, puis pause « en attente d'extraction ». S16 branchera l'extraction sur ce graphe.

### Critères d'acceptation (validés à la DoR, 2026-12-11)
- Les sources d'une UO se déclarent dans le pack, sous `products.documents.sources.<nom>` : un dossier surveillé, ou une boîte IMAP dont les pièces jointes sont prises en charge. Les identifiants sont des références de secrets.
- `intendant documents ingest <pack> --ou <UO>` relève une fois chaque source de l'UO ; chaque document admis est stocké, puis mis dans la file (Arq sur Redis, ou file locale sans Redis), et le worker démarre un traitement `document_recu`.
- Même empreinte (SHA-256 du contenu) dans la même UO : aucun second traitement, même si le document arrive par une autre source ou après un redémarrage.
- Quota horaire par source et par UO : au-delà, le document reste dans sa source (fichier laissé dans le dossier, message non marqué lu) et est repris à la relève suivante ; un événement d'audit et une alerte sont émis. Aucun document n'est perdu.
- Taille, type (reconnu au contenu, pas à l'extension) et nombre de pages bornés ; un fichier refusé est déplacé à part (dossier `refuses/`, message marqué), et le refus est audité avec sa raison, jamais avec le contenu.

### Règles et exemples
| Règle | Exemple | Résultat |
|---|---|---|
| Document admis | facture PDF de 2 pages déposée dans le dossier de la BU Services | stocké, traitement `document_recu` en pause « en attente d'extraction » |
| Pièce jointe | email avec une facture PDF et une signature PNG de 3 Ko | la facture est admise ; l'image, sous la taille minimale utile, est ignorée et auditée |
| Doublon | la même facture déposée deux fois, ou reçue par email puis déposée | un seul traitement ; le second est audité « doublon » |
| Autre UO | la même facture reçue par la BU Services France et par Exemple Deutschland | deux traitements : l'empreinte est comparée dans l'UO |
| Type reconnu au contenu | `facture.pdf` qui contient un exécutable | refusé : type non admis |
| Taille | PDF de 30 Mo, plafond 20 Mo | refusé |
| Pages | PDF de 80 pages, plafond 50 | refusé |
| Quota | 201e document de l'heure, quota 200 | laissé dans la source, alerte, repris l'heure suivante |
| Plafond assoupli | BU `max_size_mb: 50`, groupe 20 | pack invalide |
| Source indisponible | boîte IMAP injoignable | relève des autres sources ; erreur nommée, code de sortie 1 |

### Paramètres et règles de fusion
Sous `products.documents` :

| Paramètre | Défaut | Fusion |
|---|---|---|
| `ingestion.max_size_mb` | 20 | `plafond` |
| `ingestion.max_pages` | 50 | `plafond` |
| `ingestion.quota_per_hour` | 200 (par UO) | `plafond` |
| `sources.<nom>.kind` | — (`dossier` ou `imap`) | `plus_bas_l_emporte` |
| `sources.<nom>.path` | — (dossier) | `plus_bas_l_emporte` |
| `sources.<nom>.host`, `port`, `user`, `password`, `mailbox` | — (IMAP ; `password` en référence de secret) | `plus_bas_l_emporte` |
| `sources.<nom>.quota_per_hour` | 100 | `plafond` |

Types admis (contenu) : PDF, XML (factures électroniques), PNG, JPEG, TIFF. Liste fixe du produit, non surchargeable.

### Hors périmètre
GED et SharePoint comme sources ; relève continue en tâche de fond (la relève est lancée par la CLI, un ordonnanceur ou un cron) ; extraction (S16).

### Sécurité (STRIDE)
- **Déni de service :** envoi massif. Contrôle : quotas horaires par source et par UO, file asynchrone, bornes de taille et de pages vérifiées avant tout stockage.
- **Altération :** fichier déguisé (extension trompeuse), PDF piégé. Contrôle : type reconnu au contenu ; le document n'est jamais exécuté ni interprété à ce stade ; nombre de pages lu par pdfium sans rendu.
- **Divulgation :** document d'une UO visible d'une autre. Contrôle : clé de stockage préfixée par l'UO, empreinte comparée dans l'UO ; aucun contenu ni nom de fichier d'expéditeur dans les journaux, seulement l'empreinte.
- **Usurpation :** expéditeur inconnu. Hors périmètre ici (rapprochement fournisseur, S17) ; l'expéditeur est conservé comme métadonnée.
- **Répudiation :** chaque admission, refus, doublon et mise en attente est audité avec la source, l'UO et l'empreinte.

### Données de test
Factures PDF et XML du générateur (S10) ; fichiers piégés construits par les tests ; boîte GreenMail alimentée par SMTP dans la suite de contrat.

### Mesure
100 % des doublons et des fichiers hors bornes de la table écartés ; aucun document perdu au-delà du quota.

### Estimation
3 jours.

### Hypothèses prises (à confirmer)
1. La relève est déclenchée (CLI, cron) plutôt que continue : plus simple à exploiter et à tester ; une relève en boucle pourra s'ajouter sans changer le domaine.
2. Les images trop petites pour être une facture (moins de 10 Ko, logos et signatures) sont ignorées et auditées, pas refusées. Corrigé en S15 : la borne ne vise que les images, car un PDF texte ou un XML de facture électronique pèse souvent 2 à 8 Ko.
3. Un message IMAP est marqué lu quand toutes ses pièces jointes ont été admises, ignorées ou refusées ; il reste non lu si l'une est en attente de quota.

### Précisions de l'implémentation
- Moindre privilège : l'ingestion ne résout que les secrets de `products.documents.sources` (`ResolveRuntimeConfiguration` reçoit un périmètre), si bien qu'elle ne dépend pas des secrets de l'ERP.
- Un dossier relatif au pack ne peut pas en sortir ; un fichier plus gros que la borne est refusé sans être chargé.
- La boîte de test GreenMail est alimentée par SMTP dans la suite de contrat ; le pack de démonstration ne déclare qu'un dossier surveillé, pour rester utilisable sans serveur de messagerie.
- Décision d'architecture : [ADR-0016](../adr/0016-ingestion-des-documents.md).

---

## [S15] Lecture sans LLM des factures électroniques Factur-X, UBL, CII et XRechnung

**En tant que** comptable fournisseurs
**je veux** que les factures électroniques structurées soient lues directement
**afin d'** obtenir des données exactes sans coût LLM.

**Produit / contexte :** A. Documents / `documents` — **Issue :** [#29](https://github.com/mazy06/intendant/issues/29)
**UO concernées :** toutes ; Factur-X, UBL et CII surtout en France, XRechnung en Allemagne. Aucun nouveau paramètre de pack : la lecture est un comportement fixe du produit.
**Indicateur de la fiche produit :** « lecture directe des factures électroniques structurées sans LLM » ; précision 100 % sur les factures électroniques du générateur.

### Décisions de la DoR (2026-12-11)
1. La lecture se fait **dans le traitement** `document_recu` : une étape `lecture_electronique` lit le document stocké. Une facture électronique reconnue et complète passe « en attente de contrôles » (S17) avec ses données canoniques ; tout autre document reste « en attente d'extraction » (S16).
2. **Incohérence entre le PDF visible et le XML embarqué** d'une Factur-X : le XML fait foi ; l'incohérence est enregistrée, auditée, et ajoute la revue humaine obligatoire `incoherence_pdf_xml` (nouvelle valeur du catalogue S13, toujours active).
3. **Profil incomplet** (Factur-X MINIMUM ou BASIC WL, ou tout XML sans un champ obligatoire du modèle canonique) : les champs présents sont lus et conservés ; le document part en extraction (S16) avec ces champs déjà connus.

### Critères d'acceptation (validés à la DoR, 2026-12-11)
- Le format est reconnu au contenu : PDF avec XML Factur-X/ZUGFeRD embarqué, XML CII, XML UBL (facture et avoir), XRechnung (UBL ou CII avec l'identifiant de spécification XRechnung).
- Les données sont converties vers le modèle canonique (`facture` ou `avoir`, [modèles canoniques](../modeles-canoniques.md)) ; précision 100 % champ par champ contre la vérité terrain sur les factures électroniques du générateur (S10), sans aucun appel à la passerelle LLM.
- Le XML est lu sans entité externe ni DTD ni accès réseau (pas de XXE, pas de « billion laughs »), et sa taille est bornée par celle du document admis.
- Une incohérence entre le PDF visible et le XML embarqué est signalée et impose une revue humaine.

### Règles et exemples
| Règle | Exemple | Résultat |
|---|---|---|
| Factur-X | PDF Factur-X EN 16931 d'un fournisseur français | données canoniques lues dans le XML ; traitement « en attente de contrôles » |
| XRechnung | XML UBL XRechnung 3.0 d'un fournisseur allemand | lu ; format `xrechnung` enregistré |
| Avoir UBL | `CreditNote` UBL | type canonique `avoir`, `facture_origine` lue |
| Incohérence | Factur-X dont le PDF affiche 1 200,00 € et le XML 1 250,00 € TTC | données du XML ; revue humaine `incoherence_pdf_xml` |
| Profil incomplet | Factur-X MINIMUM (sans lignes ni TVA détaillée) | champs présents conservés ; « en attente d'extraction » |
| PDF ordinaire | facture PDF sans XML embarqué | « en attente d'extraction », inchangé |
| XML piégé | XML avec entité externe `SYSTEM "file:///etc/passwd"` | refusé « XML non sûr », audité ; rien n'est lu |
| XML inconnu | XML d'un autre vocabulaire | « en attente d'extraction » |

### Hors périmètre
Connexion à une plateforme agréée ou au réseau Peppol (backlog) ; validation Schematron à la réception (le validateur KoSIT reste un outil de CI, S10) ; contrôles métier (S17).

### Sécurité (STRIDE)
- **Altération :** XML piégé (XXE, expansion d'entités), PDF dont la pièce jointe n'est pas la facture. Contrôle : analyseur sans entités, DTD ni réseau ; seule la pièce jointe déclarée Factur-X/ZUGFeRD est lue ; taille bornée.
- **Usurpation :** PDF visible différent du XML (fraude par affichage). Contrôle : comparaison du numéro, de la date et du total TTC ; revue humaine obligatoire en cas d'écart.
- **Divulgation :** aucune donnée de facture dans les journaux ni l'audit (seulement le format, l'empreinte et le résultat).
- **Répudiation :** la lecture, son format et une éventuelle incohérence sont audités et tracés (étape du traitement).

### Données de test
Factures électroniques du générateur (S10, profil `petite-pme` pour les tests rapides, `eti-standard` pour la mesure) avec leur vérité terrain ; XML piégés et Factur-X incohérents construits par les tests.

### Mesure
100 % des champs canoniques exacts sur les factures électroniques du générateur ; 0 appel LLM.

### Estimation
3 jours.

### Hypothèses prises (à confirmer)
1. La comparaison PDF / XML porte sur le numéro, la date et le total TTC, cherchés dans le texte du PDF (pdfium, sans rendu) sous leurs formes française et allemande ; les autres champs ne sont pas comparés.
2. Le type canonique vient du document lui-même (code de type BT-3 : 380 facture, 381 avoir), pas du type déclaré par la source.

### Notes d'implémentation (2026-12-11)
- Domaine `documents/domain/einvoice.py` (type canonique, champs manquants, comparaison PDF / XML) ; cas d'usage `ReadElectronicInvoice` ; adaptateurs `XmlElectronicInvoiceReader` (lxml, pypdf) et `PdfiumText` ; `DocumentStore.get`.
- Socle : le graphe générique accepte une étape produit (`ProductStep`) qui choisit l'attente suivante ; `document_recu` lit la facture entre l'enregistrement et l'attente ([ADR-0017](../adr/0017-lecture-des-factures-electroniques.md)).
- Mesure : 6 581 champs sur 6 581 exacts pour les 181 factures et avoirs électroniques du jeu `eti-standard` (graine 42, sans défaut), les quatre formats reconnus ; test de contrat `test_einvoice_reader_contract.py`.
- Un XML non sûr est audité `documents.lecture.refuse` / `xml_non_sur` et le traitement se termine sans attente ; le fichier reste classé « traités » par l'ingestion, qui l'avait admis.
- Correctif S14 trouvé en mesurant : la taille minimale utile (10 Ko) écartait tous les PDF du générateur (≈ 2,5 Ko) et 94 XML électroniques sur 120 ; elle ne vise plus que les images.
- Hypothèses de la DoR appliquées telles quelles (comparaison sur numéro, date, total TTC ; type par le code BT-3).

---

## [S16] Extraction structurée des PDF et scans

**En tant que** comptable fournisseurs
**je veux** obtenir les données structurées des PDF et des scans, avec la confiance et la position de chaque champ
**afin de** concentrer ma relecture sur les champs incertains.

**Produit / contexte** — A. Documents / `documents`, avec la passerelle LLM du socle. [#30](https://github.com/mazy06/intendant/issues/30)

**UO concernées** — Toutes les UO activant le produit. Le catalogue des types, le schéma effectif, le routage des tâches sensibles et les budgets sont ceux de l'UO du traitement. La mémoire fournisseur est isolée par UO exacte, groupe compris.

**Indicateurs de la fiche produit** — Précision sur les champs clés et coût LLM par document reçu.

### Décisions validées à la DoR (2026-12-11)

1. `document_recu` déclenche S16 quand la lecture électronique renvoie `Next.EXTRACTION`. Une extraction valide se termine en `attente_controles` (S17). Une facture électronique complète rejoint directement cette attente, avec zéro appel d'extraction. Le refus d'un XML non sûr reste terminal. Un XML seul sans représentation visuelle exploitable est signalé comme non extractible.
2. Sur un PDF, utiliser le texte et ses positions lorsqu'ils sont exploitables, avec OCR local sur les pages qui en ont besoin. Appliquer le même OCR aux images admises par S14. La classification choisit dans le catalogue effectif de l'UO. Une sortie proposée par le modèle est validée localement contre le schéma `fields` de S13. Les montants gardent la représentation décimale du modèle canonique.
3. La sortie distingue les valeurs métier de leurs preuves. Un champ extrait comporte un score dans `[0, 1]` et une ou plusieurs zones repérées sur la page source, numérotée à partir de 1. Les zones reprennent l'origine haut-gauche du générateur, en points PDF ou en pixels pour les images. Pour un champ lu dans le XML, indiquer l'origine XML et la position dans le PDF si elle est vérifiable. Le score exprime une confiance d'extraction. La décision de validation relève de S18.
4. Pour une Factur-X incomplète, conserver le type canonique, les valeurs XML établies et la revue `incoherence_pdf_xml` si elle est présente. Compléter uniquement les champs manquants à partir du PDF. Si le type est inconnu, la segmentation ambiguë ou un champ obligatoire impossible à justifier, conserver la source et signaler un motif d'extraction exploitable par S18. Seules les pièces valides passent aux contrôles. Un blocage métier peut conserver un résultat partiel distinct des données validées.
5. Découper les lots sur des plages de pages contiguës, non chevauchantes, avec une place pour les pages sans pièce identifiée. Une pièce est référencée par l'UO, l'empreinte du PDF parent et sa plage de pages. Conserver les numéros de page du PDF parent. Quand une page mêle plusieurs pièces ou que la frontière entre deux pièces est incertaine, signaler le lot et conserver le PDF pour relecture. Le rejeu d'un résultat enregistré garde les mêmes références et ne refacture aucun appel.
6. La mémoire fournisseur est lue uniquement pour une identité stable et établie dans l'UO, pour le même type effectif. Un exemple contient une correction approuvée, minimisée et accompagnée d'une référence d'origine. Il aide à repérer les champs. Toute valeur de la nouvelle pièce doit être corroborée par sa propre source. S16 livre le contrat de lecture et un adaptateur câblé, avec des exemples fictifs approuvés pour la démo. S18 alimente la mémoire avec les corrections humaines et leurs motifs.

### Critères d'acceptation (validés à la DoR, 2026-12-11)

- Un PDF texte de facture FR et un scan de facture DE pris en charge par l'ingestion produisent chacun des champs conformes au schéma effectif de leur UO, localisables sur l'original. Un PDF mixte utilise l'OCR sur ses pages scannées. Un avoir et un bon de commande se classent selon les types S13 quand ils sont configurés.
- Un champ non conforme au schéma, sans preuve exploitable ou avec une boîte hors page est écarté de la sortie validée. Un champ obligatoire manquant bloque le passage de la pièce vers S17 et donne un motif stable. Une valeur XML établie conserve sa provenance sans position visuelle inventée.
- Une Factur-X complète conserve le parcours sans LLM. Dans une Factur-X incomplète, le complément issu du PDF ne remplace aucune valeur XML et la revue obligatoire existante est préservée.
- Deux factures distinctes sur des plages identifiables donnent deux pièces et deux jeux de champs, sans modifier le PDF stocké. Un résultat validé est stable après redémarrage ou rejeu. Des traitements concurrents du même parent ne publient qu'un résultat par pièce.
- Les appels de classification et d'extraction utilisent la passerelle avec la politique sensible de l'UO. Une politique sans route autorisée ou un budget épuisé bloque l'envoi. Le coût agrégé par document reçu inclut les appels effectivement imputés, y compris ceux dont la sortie est rejetée. Un incident OCR ou fournisseur conserve la source et expose un motif technique sans message brut ni boucle de relance.
- Les exemples approuvés du bon fournisseur sont retrouvés à la lecture dans la même UO et leur référence accompagne le résultat. Une UO sœur, une identité incertaine, un exemple retiré ou une mémoire indisponible donnent une extraction sans exemple. Aucun exemple n'est transmis hors de la politique de routage de l'UO.
- La suite d'injection S11 passe à 100 % avec les réponses LLM simulées ou rejouées en CI. Les vérifications couvrent l'absence de fuite, d'écriture externe et de contournement du schéma, des preuves ou du routage.

### Règles et exemples

| Règle | Exemple | Résultat |
|---|---|---|
| Schéma effectif | Une UO exige une référence de commande sur ses factures | Si la référence manque, motif de blocage. Une UO dont le schéma la laisse facultative peut transmettre la pièce aux contrôles. |
| Page source | PDF mixte avec une page texte et une page scannée de travers | OCR local sur la seconde. La preuve du champ pointe vers cette page et sa position sur l'original. |
| Autorité du XML | XML Factur-X incomplet avec 1 250,00 € TTC, PDF affichant 1 200,00 € | Valeur XML conservée, revue `incoherence_pdf_xml` maintenue. |
| Lot | Première facture sur les pages 1 et 2, seconde sur les pages 3 à 5 | Deux pièces rattachées au même PDF. Une frontière non établie donne un résultat à relire. |
| Donnée manquante | Scan illisible, page vide, JSON tronqué ou type hors catalogue | Motif stable et document conservé. Aucune sortie invalide vers S17. |
| Échec et rejeu | Budget épuisé, OCR expiré, réponse fournisseur perdue, deux reprises concurrentes | Aucun appel si le budget refuse. En cas d'échec, résultat technique traçable et source conservée. Aucun double résultat ni nouvel appel pour un résultat déjà enregistré. |
| Mémoire | Même fournisseur dans deux UO, avec une correction approuvée en France | Exemple disponible en France uniquement. La valeur de la pièce courante reste justifiée par sa propre source. |

### Architecture et configuration

- Réutiliser `DocumentStore`, la validation des types S13, `waiting_graph` et l'API publique de la passerelle LLM. Câbler dans `bootstrap` les adaptateurs de lecture PDF avec positions (pdfium), OCR local, extraction via la passerelle et lecture de la mémoire, avec des suites de contrat communes aux faux et aux adaptateurs livrés. Garder la validation des valeurs et des preuves dans `documents`.
- Réutiliser les plafonds S14 et la configuration LLM de l'UO. Aucun nouveau paramètre métier proposé. L'ADR à préparer après validation précisera le moteur OCR et ses limites de rendu, de pixels, de temps et d'appels, le stockage et l'effacement des exemples, ainsi que l'extension éventuelle du graphe générique et du contrat de la passerelle.

### Hors périmètre

Contrôles et rapprochement fournisseur faisant autorité (S17), seuil de validation et interface Angular, saisie des corrections et de leurs motifs (S18), brouillon ERP (S19), imputation analytique, généralisation de la mémoire. L'automatisation, les écritures vers les systèmes clients et le découpage de plusieurs pièces partageant une même page sont hors périmètre.

### Sécurité (STRIDE)

- **Altération et élévation de privilège** — Séparer les instructions des données provenant du PDF, de l'OCR et des exemples. Vérifier type, schéma et preuves localement. L'extracteur ne dispose d'aucun outil d'écriture externe.
- **Divulgation et usurpation** — Les factures peuvent contenir des données confidentielles et personnelles. Filtrer la mémoire par UO et identité fournisseur à la requête, minimiser les exemples et respecter la route sensible. Sans identité établie, extraire sans mémoire. Les journaux, traces et erreurs excluent le texte, les champs et les secrets.
- **Déni de service et répudiation** — Borner le rendu, l'OCR et les appels. Auditer le résultat, les refus et l'usage de la mémoire par identifiants opaques, avec UO, produit et coût. Tester les bornes, le rejeu et la concurrence.

### Données de test et mesure

Jeux `petite-pme` pour les tests rapides et `eti-standard` (graine 42) pour les mesures, en exploitant `verite-terrain/documents.jsonl`, `evaluation/produit-a.jsonl` et `evaluation/injection-produit-a.jsonl`. Ajouter des cas fictifs ciblés pour une page mixte, une frontière ambiguë, une Factur-X partielle et un exemple de mémoire retiré ou hors UO.

Mesurer par langue et UO l'exactitude des champs clés, les champs correctement localisés, les lots correctement découpés, les blocages, le coût LLM par document reçu et la latence. La précision d'au moins 95 % sur les champs clés et un coût de quelques centimes restent les hypothèses de la fiche produit. Distinguer les résultats déterministes de CI de la mesure de qualité d'un modèle en évaluation.

### Estimation et découpage validés

Le ticket estime l'extraction à 4 jours avant l'ajout de la mémoire. Trois tranches verticales, à réestimer séparément au plus à 3 jours chacune, relèvent du même ticket.

1. PDF texte à pièce unique, de l'ingestion à l'attente de contrôles, avec validation du schéma, preuves et mesure du coût.
2. Scans et PDF mixtes, lots à frontières établies et complément Factur-X. Si cette tranche dépasse le budget de 3 jours, livrer les scans et le complément en premier, puis le découpage des lots.
3. Lecture de la mémoire fournisseur avec des corrections fictives approuvées, preuve d'usage et isolation entre UO. Quand une identité ne peut pas être établie par les sources disponibles, le scénario réel de réutilisation attend le rapprochement de S17 et l'alimentation par S18.

### Validation métier (2026-12-11)

Découpage, signalement des lots ambigus et mémoire fournisseur en lecture seule validés. Les cibles de qualité et de coût de la fiche produit restent des hypothèses à mesurer.

### Notes d'implémentation de la tranche 1

- `document_recu` branche `extraction_pdf` après la lecture électronique pour un PDF ordinaire. Le résultat conforme rejoint `attente_controles`. Un blocage conserve la source et son motif en `attente_extraction`.
- Une classification et une extraction JSON passent par le modèle sensible autorisé pour l'UO. Le PDF ne fixe ni le type autorisé ni la politique. Le traitement conserve le coût des réponses valides comme rejetées. [ADR-0019](../adr/0019-extraction-des-pdf-texte.md)
- Les scénarios BDD utilisent le parcours de relève et des réponses rejouées. Ils couvrent le schéma effectif d'une UO, la localisation, le coût, le rejeu sans nouvel appel et le routage sensible en France et en Allemagne.

### Avancement de la tranche 2

- La relève traite les PDF entièrement scannés et les PDF mixtes. Le moteur OCR local restitue les citations avec les numéros de page et les coordonnées sur le PDF original. Un échec OCR conserve la source et arrête le traitement avant les appels LLM. [ADR-0019](../adr/0019-extraction-des-pdf-texte.md)
- Les fichiers PNG, JPEG et TIFF reçus seuls empruntent aussi ce parcours. Les preuves sont localisées en pixels par page ou feuillet. Une Factur-X incomplète complète les champs absents à partir du PDF, avec la provenance XML des valeurs établies et la revue existante.
- Les PDF ordinaires contenant plusieurs pièces sont découpés en plages du PDF d'origine. Les pièces valides apparaissent séparément dans « Pièces reçues ». Un lot dont le découpage reste incertain est signalé « Lot à revoir » avec accès au PDF entier.

### Notes d'implémentation de la tranche 3

- La mémoire fournisseur en lecture seule fournit des repères approuvés pour l'UO exacte et le type effectif. La démonstration porte sur une Factur-X incomplète dont le numéro de TVA fournisseur est confirmé dans le PDF. La réutilisation pour les pièces sans identité fournisseur établie relève du rapprochement S17.

## [S17] Contrôles déterministes et détection des doublons

Le responsable comptable veut contrôler chaque facture avant toute action afin de signaler les erreurs, les rapprochements incertains et les doublons.

Le produit exécute les contrôles déclarés dans le catalogue effectif après la lecture électronique ou l'extraction. Les résultats alimentent l'attente de validation. Les anomalies, les rapprochements incertains et les contrôles indisponibles ouvrent une attente de revue. Les règles et les bornes sont décrites dans l'[ADR-0020](../adr/0020-controles-et-doublons-des-documents.md). [Issue #31](https://github.com/mazy06/intendant/issues/31)

- Les scénarios BDD couvrent les totaux, leur tolérance, les identifiants, les dates et les revues obligatoires du fournisseur. Un cas allemand vérifie le référentiel de son unité.
- Une copie exacte est détectée par l'ingestion. Un duplicata est signalé par l'index S17, qui conserve la référence de la première pièce et son verdict lors d'un rejeu.
- Les tests de contrat vérifient les neuf doublons du corpus de démonstration, ainsi que l'isolation entre unités et la concurrence sur SQLite et PostgreSQL.

## [S18] Décision automatique et validation humaine

Une pièce suffisamment fiable, conforme aux contrôles et sous le plafond de son unité peut être approuvée automatiquement. Les autres pièces rejoignent la file « Validations » des comptes habilités. La fiche place l'original à côté des champs à vérifier et surligne les zones disponibles des preuves incertaines. En vue étroite, l'original précède les champs.

La validation, la correction motivée et le rejet motivé s'enregistrent avec l'acteur et la version de la pièce. Les corrections alimentent les candidats d'évaluation. Les décisions restent propres à chaque pièce dans un lot. [ADR-0021](../adr/0021-validation-des-documents.md) · [Issue #32](https://github.com/mazy06/intendant/issues/32)

## [S19] Création des brouillons ERP

Une facture approuvée devient un brouillon dans l'ERP déclaré pour son UO ou un CSV si aucun ERP n'est déclaré. La clé de destination rend la création idempotente et une panne laisse l'envoi en attente de reprise. Le traitement conserve le verdict de la validation et la référence du brouillon. [Issue #33](https://github.com/mazy06/intendant/issues/33) · [ADR-0022](../adr/0022-brouillons-erp.md)

## [S20] Serveur MCP du produit A avec les droits de l'utilisateur

**Issue** · [#34](https://github.com/mazy06/intendant/issues/34)

**DoR validée le 2026-12-12.** La lecture authentifiée, la demande de brouillon et son approbation web sont implémentées. [ADR-0023](../adr/0023-lecture-mcp-des-factures.md) · [ADR-0024](../adr/0024-demandes-de-brouillon-mcp.md)

Un utilisateur recherche et consulte ses factures depuis un agent externe. Il peut demander la création d'un brouillon pour une facture déjà approuvée, selon ses droits et la politique de son unité.

### Décisions de périmètre

- Utiliser Streamable HTTP et Keycloak. Le client de démonstration est préenregistré. Le serveur publie les métadonnées de la ressource et vérifie sur chaque appel le jeton utilisateur, son audience MCP, la permission demandée et le client identifié par les revendications signées. [Spécification d'autorisation MCP](https://modelcontextprotocol.io/specification/latest/basic/authorization)
- Exposer deux outils de lecture, la recherche paginée par référence et la consultation par identifiant de pièce. Réutiliser la projection documentaire et le périmètre de l'API. Limiter les réponses aux champs nécessaires, dont la référence, l'unité, le statut et les résultats de traitement utiles. Les fichiers d'origine et le texte OCR intégral restent hors de cette tranche.
- Exposer ensuite une demande de brouillon qui reçoit uniquement l'identifiant de la pièce. Intendant déduit les données du brouillon et la destination depuis la facture approuvée et le pack effectif. Réutiliser le traitement et la clé d'idempotence de S19. La permission MCP de demander un brouillon doit être accordée explicitement au client, à l'utilisateur et à l'action dans son unité.
- Une action soumise à approbation par le pack crée une demande persistante liée à la version de la facture. Une décision humaine côté web déclenche l'envoi seulement après vérification de la version et des droits. La boîte d'approbations unifiée du produit F arrive plus tard. Pour S20, prévoir une action de revue réservée aux demandes du produit A dans la console.
- Auditer les appels métier avec le sujet utilisateur et l'identifiant du client signés, l'outil, le résultat et l'unité quand elle est autorisée. Les quotas sont configurables et appliqués par couple utilisateur–client, avec une borne distincte pour les demandes de brouillon. Le client de démonstration permet de vérifier les refus sans utiliser de données réelles.

### Règles et exemples à couvrir en BDD

| Règle | Exemple attendu |
|---|---|
| Authentifier l'utilisateur et identifier le client | Une absence de jeton ou une audience erronée interrompt la requête avant la lecture. Un jeton utilisateur destiné au MCP et émis pour le client inscrit permet d'appeler les outils autorisés. |
| Appliquer les droits effectifs sur chaque pièce | Un comptable de la BU Services retrouve sa facture. Le même identifiant de pièce hors périmètre ou inexistant produit une réponse indistinguable. La recherche et les totaux portent sur les seules pièces visibles. |
| Garder les documents dans leur rôle de données | Un champ contenant une instruction reste une valeur du résultat structuré. Il ne modifie aucun droit, ne change pas la destination et ne provoque aucune écriture. |
| Tracer et limiter les appels | Quand le quota est épuisé, la requête suivante est refusée avant le traitement. Le journal garde le sujet, le client, l'outil et le résultat, sans jeton ni contenu de facture. |
| Exécuter un brouillon autorisé via S19 | Une facture approuvée et éligible déclenche le traitement prévu par le pack. Une demande répétée ou simultanée retrouve le même résultat. Une facture en attente ou rejetée ne déclenche aucun envoi. |
| Respecter la politique d'approbation | Une action soumise à revue crée une seule demande et n'appelle pas l'ERP. L'envoi attend l'approbation web d'un compte habilité. Une décision sur une version dépassée est refusée. Une action bloquée ne crée aucune demande. |

### Découpage

1. **Lecture authentifiée** · Recherche et consultation, raccrochées aux cas d'usage Documents. Contrats MCP et Keycloak sur le pack démo, tests français et allemands, audit, quotas, isolation et données d'injection fictives.
2. **Demande de brouillon** · Politique d'action, persistance de la demande et revue web minimale. Contrats Odoo et ERPNext via S19, panne, rejeu, absence d'écriture avant approbation et concurrence.

Hors périmètre · MCP des autres produits, approbation depuis l'agent, boîte d'approbations unifiée, comptabilisation ou paiement, rejeu en masse des factures historiques et déploiement public.
