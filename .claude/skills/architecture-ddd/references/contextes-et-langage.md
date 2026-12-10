# Contextes métier, carte des relations et langage métier

## Contextes (bounded contexts)

| Contexte | Type de sous-domaine | Responsabilité | Produit |
|---|---|---|---|
| `organisation` | Support (mais critique) | Arbre des UO, configuration effective, import de l'annuaire, rattachements et rôles | Socle |
| `documents` | **Cœur** | Réception, extraction, contrôles, validation, publication vers les systèmes cibles | A |
| `donnees` | Cœur | Couche sémantique, génération et validation de requêtes, rapports | B |
| `connaissances` | Cœur | Service de connaissances, compréhension et routage des demandes, réponses citées | C |
| `gouvernance` | Support | Évaluations, activation des produits par UO, budgets, kill switch, registre des traitements | D |
| `shared_kernel` | Noyau partagé | Types communs minimes et stables | — |
| `socle` | Générique | Passerelle LLM, audit, traces, file de tâches | — |

Le `shared_kernel` doit rester **petit** : tout ajout est discuté, car il couple tous les contextes.

## Carte des relations

```
                   ┌──────────────────┐
                   │   organisation    │  Open Host Service : expose la configuration
                   │  (amont de tous)  │  effective et les droits via organisation.public
                   └────────┬─────────┘
          conformiste       │       conformiste
     ┌──────────────┬───────┼────────┬───────────────┐
     ▼              ▼       ▼        ▼               │
 documents       donnees  connaissances  gouvernance ◄┘
     │              │          │            ▲
     └──────────────┴──────────┴────────────┘
        événements de domaine publiés (audit, coûts, résultats)

 Systèmes externes (ERP, GED, ticketing, LLM) ──► couche anti-corruption
 (adaptateurs dans infrastructure/, mapping vers le modèle canonique)
```

- `organisation` est en amont : les autres contextes acceptent son modèle de configuration (relation conformiste) via `organisation.public`.
- `gouvernance` écoute les événements des autres contextes ; elle ne les appelle pas pour décider à leur place, sauf le kill switch exposé via `gouvernance.public`.
- `connaissances` peut transmettre une facture reçue par email à `documents` via `documents.public.submit_document(...)`.

## Glossaire du langage métier

Les identifiants du code sont en anglais ; le vocabulaire utilisateur, la documentation et les scénarios BDD sont en français. Ce tableau fait foi : un nouveau concept est ajouté ici avant d'être codé.

| Terme métier (français) | Identifiant (code) | Définition |
|---|---|---|
| Unité organisationnelle (UO) | `OrgUnit`, `OrgUnitId` | Nœud de l'arbre de l'organisation |
| Configuration effective | `EffectiveConfig` | Configuration d'une UO après fusion de ses ancêtres |
| Surcharge | `Overlay` | Configuration propre à une UO |
| Valeur verrouillée | `locked` | Paramètre non modifiable par les niveaux inférieurs |
| Profil réglementaire | `RegulatoryProfile` | Ensemble de contrôles imposés à une UO |
| Document | `Document` | Fichier reçu à traiter, racine d'agrégat du contexte `documents` |
| Type de document | `DocumentType` | Facture, avoir, bon de commande, contrat… avec schéma et règles |
| Champ extrait | `ExtractedField` | Valeur, confiance, position dans le document |
| Score de confiance | `ConfidenceScore` | Valeur entre 0 et 1 |
| Seuil d'automatisation | `auto_validation_threshold` | Confiance minimale pour l'action automatique |
| Plafond automatique | `max_auto_amount` | Montant maximal traité sans humain |
| Tâche de validation | `ReviewTask` | Demande de décision humaine |
| Brouillon de facture | `DraftInvoice` | Facture créée non validée dans l'ERP |
| Doublon probable | `SuspectedDuplicate` | Document probablement déjà reçu |
| Fournisseur | `Supplier` | Modèle canonique fournisseur |
| Montant | `Money` | Valeur décimale + devise |
| Couche sémantique | `SemanticLayer` | Tables, glossaire, indicateurs de `donnees` |
| Indicateur | `Metric` | Calcul défini une fois (ex. CA net) |
| Demande | `Request` | Question, ticket ou email entrant dans `connaissances` |
| Escalade | `Escalation` | Transfert à un humain avec résumé |
| Jeu de référence | `GoldenSet` | Entrées et résultats attendus pour les évaluations |
| Activation de produit | `ProductActivation` | Statut d'un produit pour une UO |
| Coupure d'urgence | `KillSwitch` | Désactivation immédiate d'un produit ou outil |
| Capacité (d'un adaptateur) | `Capability` | Ce qu'un adaptateur sait faire |
