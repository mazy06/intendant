# Bloc 1b — Données de démonstration

Stories du bloc 1b de la [roadmap](../../cadrage/10-roadmap.md). Spécification : [cadrage 12](../../cadrage/12-donnees-demonstration.md).

| Story | Titre | Contexte | Estimation | Dépend de | Issue |
|---|---|---|---|---|---|
| S9 | Générateur déterministe : organisation, annuaire, référentiels | `demo` | 2 j | S3 | [#23](https://github.com/mazy06/morphic-ai/issues/23) |
| S10 | Factures, avoirs et commandes FR / DE, PDF et formats électroniques, vérité terrain | `demo` | 3 j | S9 | [#24](https://github.com/mazy06/morphic-ai/issues/24) |
| S11 | Catalogue de défauts volontaires | `demo` | 2 j | S10 | [#25](https://github.com/mazy06/morphic-ai/issues/25) |
| S12 | Odoo et ERPNext en conteneurs, transactions injectées | `demo` | 3 j | S9, S10 | [#26](https://github.com/mazy06/morphic-ai/issues/26) |

## [S9] Générateur déterministe du groupe fictif : organisation, annuaire et référentiels

**En tant que** développeur ou évaluateur de la plateforme
**je veux** générer en une commande un groupe fictif complet et reproductible
**afin de** évaluer chaque produit sur des données réalistes dont la vérité terrain est connue.

**Produit / contexte :** `demo` (nouveau contexte, outillage hors cœur métier) — **Issue :** [#23](https://github.com/mazy06/morphic-ai/issues/23)

### Critères d'acceptation (validés à la DoR, 2026-12-10)
- `morphic demo generate --seed 42 --profile eti-standard --out demo/` écrit l'annuaire (export SCIM 2.0), les référentiels (fournisseurs, clients, produits, plans de comptes groupe et local, taux de change) et la vérité terrain des droits attendus par utilisateur.
- Profil `eti-standard` : environ 1 500 salariés (choix validé), 3 BU dans 2 pays ; profil `petite-pme` : une seule entité.
- Les comptes de démonstration existants (alice.martin, bruno.petit, clara.weber, david.roux, emma.klein) sont conservés avec leurs rattachements, les salariés générés s'ajoutent autour (choix validé) : la démonstration S8 et le royaume Keycloak continuent de fonctionner.
- Même graine, même profil : fichiers identiques octet pour octet ; autre graine : données différentes.
- Aucune donnée réelle : domaines en `.test`, identifiants et IBAN fictifs, chaque fiche marquée `fictif`, manifeste `fictif: true`.
- L'annuaire généré s'importe dans le pack du profil (`packs/exemple-groupe`, `packs/exemple-pme`) et les droits obtenus sont exactement ceux de la vérité terrain.

### Règles et exemples
| Règle | Exemple | Résultat |
|---|---|---|
| Volume | `eti-standard` | 1 500 salariés, dont ≈ 3 % inactifs et ≈ 10 % au siège (sans groupe d'UO) |
| Langue des noms | BU allemande | prénoms et noms allemands, identifiant sans accent (`jürgen.müller` → `juergen.mueller`) |
| Homonymes | deux « marie.dupont » | `marie.dupont`, `marie.dupont2` |
| Droits attendus | bruno.petit | services, comptabilité, équipements France |
| Inactif | david.roux | aucun droit |
| Identifiants | fournisseur français | SIREN à clé de Luhn, TVA `FR` + clé, IBAN à clé mod 97 valides |
| Profil inconnu | `--profile geant` | refus, code 2, rien d'écrit |
| Dossier occupé | `--out` contient d'autres fichiers | refus, code 2, rien d'écrasé |

### Hors périmètre
Documents (S10), défauts volontaires (S11), injection dans les ERP (S12), profil `stress`.

### Sécurité (STRIDE)
- **Divulgation :** aucune donnée personnelle réelle ; domaines réservés `.test` ; marquage `fictif`.
- **Altération :** le générateur n'écrase jamais un dossier qu'il n'a pas produit (présence du manifeste).

### Données de test
Le générateur lui-même ; packs `exemple-groupe` et `exemple-pme`.

### Estimation
2 jours.

### Hypothèses prises (à confirmer)
1. Pas de bibliothèque Faker : ses sorties changent d'une version à l'autre, ce qui casserait la reproductibilité ; vocabulaires intégrés au générateur.
2. Le générateur produit des **données**, pas la configuration : chaque profil a son pack écrit à la main dans `packs/`.
3. Les salariés du siège n'appartiennent à aucun groupe d'UO : l'import les compte « sans groupe associé », comme emma.klein.

## [S10] Factures, avoirs et commandes FR / DE, PDF et formats électroniques, vérité terrain

**En tant que** évaluateur du produit A
**je veux** disposer de factures, avoirs et bons de commande générés avec la valeur exacte et la position de chaque champ
**afin de** mesurer la précision de l'extraction sans annotation manuelle.

**Produit / contexte :** `demo` — **Issue :** [#24](https://github.com/mazy06/morphic-ai/issues/24)

### Critères d'acceptation (validés à la DoR, 2026-12-10)
- `morphic demo generate` produit aussi les achats : commande, réception, facture et, pour environ un achat sur dix, un avoir ; le lien commande ↔ réception ↔ facture ↔ avoir est écrit dans la vérité terrain.
- Profil `eti-standard` : environ 600 documents (choix validé), dont environ 60 % pour l'entité française et 40 % pour l'entité allemande.
- PDF en français pour la France, en allemand pour l'Allemagne, avec trois mises en page par langue ; un fournisseur garde toujours la même mise en page.
- Factures électroniques : Factur-X (PDF avec XML CII embarqué) et CII seul pour la France, UBL et XRechnung pour l'Allemagne, au profil EN 16931. Validation XSD à chaque génération et validation complète par le validateur officiel KoSIT (schéma, Schematron EN 16931 et XRechnung) en CI (choix validé).
- Vérité terrain JSONL : pour chaque document, son type et, pour chaque champ, la valeur normalisée, le texte affiché, la page et la boîte (en points, origine en haut à gauche).
- Le jeu d'évaluation du produit A (`evaluation/produit-a.jsonl`) est écrit avec les données : chaque facture et avoir, ses fichiers et ses valeurs attendues.
- Même graine : fichiers identiques octet pour octet, PDF et Factur-X compris.

### Règles et exemples
| Règle | Exemple | Résultat |
|---|---|---|
| Montants | ligne 3 × 12,50 € | montant HT 37.50, TVA calculée par taux sur le total HT, arrondie au centime |
| TVA | France / Allemagne | 20 % / 19 % (taux normal, catégorie `S`) |
| Réception partielle | 10 reçus sur 12 commandés | la facture porte 10 |
| Avoir | retour d'une partie d'une ligne | montants positifs, type 381, référence de la facture |
| Affichage | 1234,5 en français / allemand | « 1 234,50 » / « 1.234,50 » ; date « 04/03/2026 » / « 04.03.2026 » |
| Valeur attendue | même montant | `1234.50` ; date `2026-03-04` |
| Plusieurs pages | facture de 30 lignes | les lignes et totaux de la page 2 sont positionnés sur la page 2 |
| Numéros | fournisseurs différents | séries propres à chaque fournisseur ; fichiers préfixés par l'identifiant du fournisseur |

### Hors périmètre
Contrats, scans dégradés et défauts volontaires (S11), injection dans les ERP (S12), conformité PDF/A-3 complète du Factur-X (polices non embarquées, voir la dette), devises autres que l'euro, plusieurs taux de TVA par facture.

### Sécurité (STRIDE)
- **Divulgation :** fournisseurs, IBAN et numéros de téléphone fictifs (plages réservées à la fiction), domaines en `.test`.
- **Altération :** même règle que S9 : aucun dossier étranger au générateur n'est écrasé.

### Données de test
Profils `eti-standard` et `petite-pme` ; validateur KoSIT 1.6.3 et configuration XRechnung 3.0.2 (2026-08-31), empreintes SHA-256 figées.

### Estimation
3 jours.

### Hypothèses prises (à confirmer)
1. Les PDF reproduisent la structure des documents ERP (en-tête, parties, lignes, totaux) sans imiter l'apparence d'un éditeur : trois mises en page génériques par langue.
2. La réception n'a pas de PDF : c'est une donnée de transaction (bon de réception interne), présente dans `transactions/achats.jsonl`.
3. Les documents électroniques autres que Factur-X accompagnent le PDF de la même facture (même valeurs) : la vérité terrain des positions porte sur le PDF.
