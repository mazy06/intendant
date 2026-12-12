# Démonstration Intendant en 10 minutes

Préparer le jeu fictif en suivant la section **Démarrer** du [README](../../README.md), puis vérifier la présence de `DEMO-IBAN`, `DEMO-LOT-A` et d’une pièce en attente de validation. Garder la [preuve S27](recette-s27.md) et les [scores](scores-s27.json) ouverts. Pour présenter le lien ERP, vérifier au préalable qu’un document approuvé possède un brouillon créé dans l’ERP local.

| Temps | Écran ou commande | Ce que le public doit voir |
|---|---|---|
| 00:00–01:00 | Accueil, puis connexion | Intendant traite les documents selon les règles de chaque unité. Utiliser uniquement les comptes fictifs. |
| 01:00–02:15 | **Configuration** → **Paramètres**, puis **Surcharges** | Comparer France et Allemagne. Montrer les valeurs effectives ainsi que leur provenance. |
| 02:15–03:30 | `uv run python scripts/verifier_nouvelle_bu.py` | Rejouer l’ajout de Maintenance. Lire le budget, l’origine du connecteur, le seuil et les accès de Bruno et Clara. Préciser le périmètre du chronométrage. |
| 03:30–05:00 | **Pièces reçues**, rechercher `DEMO-LOT-A` | Ouvrir le PDF, montrer le zoom et la liste de contrôle, puis ouvrir le détail des contrôles métier. Présenter le statut d’un lot ambigu si disponible. |
| 05:00–06:30 | **Validations**, rechercher `DEMO-IBAN` | Ouvrir la fiche, repérer le motif de revue et sa preuve. Pour une présentation en lecture seule, laisser la décision en attente. |
| 06:30–07:30 | **Pièces reçues**, filtre **Brouillon créé** si disponible | Montrer le statut et le lien vers Odoo ou ERPNext. Ouvrir uniquement un brouillon déjà créé dans l’ERP de démonstration. |
| 07:30–08:45 | **Gouvernance** | Retrouver l’unité, le journal et les coûts. Montrer le périmètre du groupe ou de l’unité attribué au compte. |
| 08:45–10:00 | **Recette S27** et scores JSON | Présenter les 13 cas avec leurs dénominateurs. Conclure en proposant de mesurer les mêmes indicateurs sur un échantillon du prospect autorisé et isolé. |
