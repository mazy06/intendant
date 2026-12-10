# Pack de démonstration — Groupe Exemple Industries

Groupe fictif : 3 BU dans 2 pays (France sur Odoo, Allemagne sur ERPNext). L'arbre des UO est déduit de `overlays/` : un dossier par entité (`_entite.yaml` pour ses valeurs), un fichier par BU.

```bash
uv run plateforme pack validate packs/exemple-groupe
uv run plateforme pack resolve packs/exemple-groupe --ou exemple-deutschland/bu-equipements
```

Écart volontaire avec l'exemple du cadrage : `security.pii_masking` n'est pas verrouillé mais protégé par la stratégie `ensemble_croissant`, pour qu'une BU puisse ajouter un masquage sans jamais en retirer. Seul `security.audit` est verrouillé, par les valeurs par défaut du produit.
