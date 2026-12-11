# Modèles canoniques des documents d'achat

Format commun d'une facture, d'un avoir et d'un bon de commande, quel que soit l'ERP de l'UO (décision D8 du cadrage). L'extraction produit ces champs ; chaque connecteur les traduit vers son ERP. Source : `src/intendant/shared_kernel/documents.py` ; un type de document qui déclare `canonical` doit déclarer et rendre obligatoires tous les champs obligatoires de son modèle ([ADR-0015](adr/0015-types-de-document-declares-dans-le-pack.md)).

Conventions : montants en texte décimal à point (`"1234.50"`, jamais un flottant) ; dates ISO 8601 (`2026-03-01`) ; devise ISO 4217 (`EUR`). Les noms sont ceux de la vérité terrain du générateur de démonstration (S10).

| Champ | Facture | Avoir | Bon de commande | Description |
|---|---|---|---|---|
| `numero` | obligatoire | obligatoire | obligatoire | Numéro du document chez l'émetteur |
| `date` | obligatoire | obligatoire | obligatoire | Date d'émission |
| `echeance` | facultatif | facultatif | — | Date d'échéance du paiement |
| `commande` | facultatif | facultatif | — | Numéro de la commande d'achat rapprochée |
| `facture_origine` | — | obligatoire | — | Facture annulée ou corrigée par l'avoir |
| `fournisseur_nom` | obligatoire | obligatoire | obligatoire | Raison sociale du fournisseur |
| `fournisseur_tva` | facultatif | facultatif | facultatif | Numéro de TVA intracommunautaire |
| `fournisseur_siren` | facultatif | facultatif | — | SIREN (fournisseurs français) |
| `fournisseur_iban` | facultatif | facultatif | — | IBAN imprimé ; tout changement passe par un humain |
| `fournisseur_siret` | facultatif | facultatif | — | Identifiant d'établissement français, contrôlé lorsqu'il est fourni |
| `client_nom`, `client_tva` | facultatif | facultatif | `client_nom` facultatif | Entité acheteuse du groupe |
| `total_ht` | obligatoire | obligatoire | obligatoire | Total hors taxes |
| `taux_tva` | facultatif | facultatif | — | Taux de TVA appliqué, en pourcentage |
| `total_tva` | obligatoire | obligatoire | — | Montant de TVA |
| `total_ttc` | obligatoire | obligatoire | — | Total toutes taxes comprises |
| `devise` | obligatoire | obligatoire | obligatoire | Code ISO 4217 |
| `lignes` | facultatif | facultatif | facultatif | Lignes : `reference`, `designation`, `quantite`, `prix_unitaire`, `montant_ht` |
