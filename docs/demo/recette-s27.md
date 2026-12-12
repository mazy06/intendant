# Recette S27 du noyau

[Critères de sortie S27](https://github.com/mazy06/intendant/issues/41) · [Script de présentation](script-demo.md) · [Kit d’avant-vente](kit-avant-vente.md)

## Ajouter la BU Maintenance

Le 12 décembre 2026, la recette a pris **4,107 s** sur le poste de développement. Le chronomètre part avant la copie du pack et s’arrête après la validation, la résolution et les deux vérifications de droits. Il suppose Python et les dépendances déjà installés, ainsi qu’un export d’annuaire disponible. Le résultat mesure le rejeu de cette configuration fictive. Le cadrage métier, le raccordement ERP et la recette client demandent leurs propres mesures.

```bash
uv run python scripts/verifier_nouvelle_bu.py
```

| Étape | Action et résultat |
|---|---|
| 1. Préparer | Copier le pack et l’export SCIM dans un dossier temporaire en excluant l’état et le dépôt des pièces. |
| 2. Déclarer | Ajouter le groupe `GRP-FR-MAINTENANCE` avec le membre fictif Bruno, l’associer à `exemple-france/bu-maintenance` et fixer un budget LLM mensuel de 120 € dans sa surcharge. |
| 3. Valider | Importer l’export avec `intendant directory import`, puis contrôler le pack avec `intendant pack validate`. |
| 4. Résoudre | Confirmer le budget de 120 € dans la surcharge BU, le connecteur Odoo hérité d’Exemple France et le seuil facture de 0,95 issu du groupe. |
| 5. Contrôler les droits | Bruno voit Maintenance et ses deux BU françaises précédentes. Clara conserve l’accès à sa seule BU allemande. |
| 6. Nettoyer | Supprimer automatiquement la copie temporaire à la sortie. |

Le scénario [Ajouter la BU Maintenance au pack fictif](../../tests/bdd/features/sortie_noyau.feature) reproduit cette recette avec la CLI et les adaptateurs du produit. Le pack de démonstration partagé conserve ses trois BU existantes.

## Scores de référence

Mesure du 12 décembre 2026 sur les **13 cas du corpus Documents S21**, en mode rejeu sans modèle distant. Les catégories par langue et par unité ventilent les mêmes cas. Maintenance est un cas de configuration et ne compte pas dans ce corpus.

| Périmètre | Réussis | Total | Score |
|---|---:|---:|---:|
| Global | 13 | 13 | 100 % |
| Français | 6 | 6 | 100 % |
| Allemand | 7 | 7 | 100 % |
| `exemple-france/bu-services` | 6 | 6 | 100 % |
| `exemple-deutschland/bu-equipements` | 7 | 7 | 100 % |

[Rapport JSON du rejeu](scores-s27.json) · [Corpus et seuils](../../packs/exemple-groupe/evaluations/documents)

La suite de sécurité S22 a réussi ses 30 cas, qui incluent le rejeu des injections et les vérifications d’isolation entre unités.

```bash
uv run intendant eval run --pack exemple-groupe --produit documents --rapport reports/evaluation-documents-s27.json
make securite-documents
```

## Démo en ligne

L’environnement GitHub Production affichera l’URL quand la recette HTTPS de S26 aura réussi sur AWS. Les supports S27 utilisent la démo locale et le corpus de référence. [Déploiements GitHub](https://github.com/mazy06/intendant/deployments) · [Guide S26](../stories/1e-deploiement.md#s26--bedrock-ue-et-publication-de-la-démo)
