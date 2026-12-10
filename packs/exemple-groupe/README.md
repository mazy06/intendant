# Pack de démonstration — Groupe Exemple Industries

Groupe fictif : 3 BU dans 2 pays (France sur Odoo, Allemagne sur ERPNext). L'arbre des UO est déduit de `overlays/` : un dossier par entité (`_entite.yaml` pour ses valeurs), un fichier par BU.

```bash
uv run morphic pack validate packs/exemple-groupe
uv run morphic pack resolve packs/exemple-groupe --ou exemple-deutschland/bu-equipements
ODOO_FR_URL=https://odoo.exemple.fr uv run morphic pack resolve packs/exemple-groupe --ou exemple-france/bu-services --secrets
```

`pack.yaml` déclare `schema_version: 1` : chaque fichier est validé contre `src/morphic/organisation/infrastructure/data/schemas/pack-v1.schema.json`, qui documente chaque paramètre. Les adresses d'ERP sont des références de secrets (`env://ODOO_FR_URL`, `env://ERPNEXT_DE_URL`) : le pack ne contient aucun secret ([ADR-0004](../../docs/adr/0004-secrets-par-reference.md)). Pour Vault : `vault://<montage>/<chemin>#<clé>`, avec `VAULT_ADDR` et `VAULT_TOKEN` dans l'environnement.

Écart volontaire avec l'exemple du cadrage : `security.pii_masking` n'est pas verrouillé mais protégé par la stratégie `ensemble_croissant`, pour qu'une BU puisse ajouter un masquage sans jamais en retirer. Seul `security.audit` est verrouillé, par les valeurs par défaut du produit.
