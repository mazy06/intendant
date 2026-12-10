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
