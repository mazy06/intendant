# Pack de démonstration — Groupe Exemple Industries

Groupe fictif : 3 BU dans 2 pays (France sur Odoo, Allemagne sur ERPNext). L'arbre des UO est déduit de `overlays/` : un dossier par entité (`_entite.yaml` pour ses valeurs), un fichier par BU.

```bash
uv run intendant pack validate packs/exemple-groupe
uv run intendant pack resolve packs/exemple-groupe --ou exemple-deutschland/bu-equipements
ODOO_FR_URL=https://odoo.exemple.fr uv run intendant pack resolve packs/exemple-groupe --ou exemple-france/bu-services --secrets
```

## Annuaire

`directory.yaml` associe chaque groupe de l'annuaire (son `displayName` SCIM) à une UO. `annuaire-demo/` est un export SCIM 2.0 **fictif** (domaine `exemple-industries.test`) : 5 utilisateurs, dont un inactif et un sans groupe associé.

```bash
uv run intendant directory import packs/exemple-groupe --scim packs/exemple-groupe/annuaire-demo
uv run intendant directory user packs/exemple-groupe alice.martin@exemple-industries.test
uv run intendant pack resolve packs/exemple-groupe --ou exemple-france/bu-services/comptabilite
```

L'instantané est écrit dans `.intendant/annuaire.json` (droits 0600, jamais versionné). Une fois importé, `pack validate` refuse une surcharge qui vise une UO absente de l'annuaire ; `exemple-france/bu-services/comptabilite`, connue seulement de l'annuaire, hérite de `bu-services` ([ADR-0005](../../docs/adr/0005-annuaire-importe-en-instantane.md)).

## Schéma et secrets

`pack.yaml` déclare `schema_version: 1` : chaque fichier est validé contre `src/intendant/organisation/infrastructure/data/schemas/pack-v1.schema.json`, qui documente chaque paramètre. Les adresses d'ERP sont des références de secrets (`env://ODOO_FR_URL`, `env://ERPNEXT_DE_URL`) : le pack ne contient aucun secret ([ADR-0004](../../docs/adr/0004-secrets-par-reference.md)). Pour Vault : `vault://<montage>/<chemin>#<clé>`, avec `VAULT_ADDR` et `VAULT_TOKEN` dans l'environnement.

Écart volontaire avec l'exemple du cadrage : `security.pii_masking` n'est pas verrouillé mais protégé par la stratégie `ensemble_croissant`, pour qu'une BU puisse ajouter un masquage sans jamais en retirer. Seul `security.audit` est verrouillé, par les valeurs par défaut du produit.

## Types de document (produit A)

Le groupe ajuste les types du produit (seuil de confiance et plafond de la facture et de l'avoir, circuit de la facture par paliers) et ajoute un type sans code, `note_de_frais`. L'entité allemande durcit le plafond de la facture (2 000 €) ; la BU Services France a son propre circuit pour les notes de frais.

La BU Services France dispose d'un [instantané fictif de mémoire fournisseur](memoire-fournisseurs/exemple-france/bu-services/exemples.json). Pour le fournisseur fictif `FR15000000001`, le repère approuvé invite l'extracteur à chercher la TVA dans les totaux d'une facture. Le numéro de TVA du fournisseur doit figurer dans le XML et dans le PDF de la Factur-X incomplète. Les scénarios BDD de S16 utilisent cette configuration via la relève des documents.

Les contrôles S17 disposent d'un fournisseur fictif par référentiel de démonstration, dans les BU [Services France](referentiel-fournisseurs/exemple-france/bu-services/fournisseurs.json) et [Équipements Allemagne](referentiel-fournisseurs/exemple-deutschland/bu-equipements/fournisseurs.json). La relève déclenche une revue si le fournisseur n'est pas reconnu dans l'unité ou si l'IBAN diffère de sa référence.

```bash
uv run intendant documents types packs/exemple-groupe --ou exemple-deutschland/bu-equipements
```


## Sources de documents (produit A)

La BU Services France relève le dossier `depot/exemple-france/bu-services` du pack (au plus 50 documents par heure). Un fichier déposé est classé ensuite dans `traites/`, `refuses/` ou `ignores/` ; au-delà du quota, il reste en place jusqu'à la relève suivante.

```bash
uv run intendant documents ingest packs/exemple-groupe --ou exemple-france/bu-services
```

Une boîte IMAP se déclare de la même façon ; son mot de passe est une référence de secret :

```yaml
products:
  documents:
    sources:
      boite:
        kind: imap
        host: imap.exemple-industries.test
        user: factures-fr
        password: env://IMAP_FACTURES_FR
        quota_per_hour: 100
```
