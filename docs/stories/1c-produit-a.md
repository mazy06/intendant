# Bloc 1c — Produit A, factures

Stories du bloc 1c de la [roadmap](../../cadrage/10-roadmap.md). Spécification : [fiche produit A](../../cadrage/03-produit-documents.md).

| Story | Titre | Contexte | Estimation | Dépend de | Issue |
|---|---|---|---|---|---|
| S13 | Type de document déclaré dans le pack : schéma, contrôles, seuils, action, circuit | `documents` | 2 j | S1, S2 | [#27](https://github.com/mazy06/morphic-ai/issues/27) |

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
- Une surcharge qui assouplit une règle de sécurité d'un type rend `morphic pack validate` en échec (code 1), avec le fichier, le paramètre et la raison : seuil abaissé, plafond relevé, contrôle retiré, revue humaine obligatoire retirée.
- La règle fixe du produit « un changement d'IBAN passe toujours par un humain » s'impose à tout type, y compris au niveau du groupe.
- `morphic documents types <pack> --ou <UO>` affiche les types effectifs de l'UO et l'origine de chaque valeur ; `morphic documents check` vérifie un document JSON contre son type (code 1 s'il n'est pas conforme, champ nommé, valeur jamais recopiée).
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
4. Les règles propres au contexte `documents` sont vérifiées par `morphic pack validate` via un port de règles de pack déclaré par `organisation` et branché dans la racine de composition.
