# Bloc 1c — Produit A, factures

Stories du bloc 1c de la [roadmap](../../cadrage/10-roadmap.md). Spécification : [fiche produit A](../../cadrage/03-produit-documents.md).

| Story | Titre | Contexte | Estimation | Dépend de | Issue |
|---|---|---|---|---|---|
| S13 | Type de document déclaré dans le pack : schéma, contrôles, seuils, action, circuit | `documents` | 2 j | S1, S2 | [#27](https://github.com/mazy06/morphic-ai/issues/27) |
| S14 | Ingestion depuis un dossier surveillé et une boîte email | `documents` | 3 j | S13, S6 | [#28](https://github.com/mazy06/morphic-ai/issues/28) |
| S15 | Lecture sans LLM des factures électroniques Factur-X, UBL, CII et XRechnung | `documents` | 3 j | S13, S10, S14 | [#29](https://github.com/mazy06/morphic-ai/issues/29) |

---

## [S13] Type de document déclaré dans le pack

**En tant qu'** administrateur de BU
**je veux** déclarer un type de document (champs, contrôles, seuils, action cible, circuit de validation) dans le pack
**afin d'** ajouter ou adapter un type sans modifier le code.

**Produit / contexte :** A. Documents / `documents` (nouveau contexte) — **Issue :** [#27](https://github.com/mazy06/morphic-ai/issues/27)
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

**Produit / contexte :** A. Documents / `documents` — **Issue :** [#28](https://github.com/mazy06/morphic-ai/issues/28)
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

**Produit / contexte :** A. Documents / `documents` — **Issue :** [#29](https://github.com/mazy06/morphic-ai/issues/29)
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

