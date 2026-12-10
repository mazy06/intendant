# 03 — Module Extraction documentaire vers l'ERP

## 1. Problème et valeur
Les équipes comptabilité, achats et administration ressaisissent à la main des factures, bons de commande, bons de livraison et contrats. Coût typique : plusieurs minutes par document, des erreurs de saisie, des retards de paiement et des pénalités.

**Valeur :** réduire le temps de traitement d'un document de plusieurs minutes à quelques secondes de validation, avec moins d'erreurs et une piste d'audit complète.

## 2. Utilisateurs

| Persona | Besoin | Interaction |
|---|---|---|
| Comptable fournisseur | Saisir vite et juste | Valide ou corrige les extractions incertaines |
| Responsable comptable | Contrôler, clôturer | Tableau de bord, exceptions, statistiques |
| Acheteur | Rapprocher commande et facture | Consulte les écarts |
| Administrateur | Paramétrer | Schémas, seuils, règles dans le pack |

## 3. Périmètre fonctionnel

### MVP
- Ingestion depuis un dossier surveillé et une boîte email dédiée (PDF, images).
- Classification du type de document (facture, avoir, bon de commande, autre).
- Extraction structurée selon le schéma du pack, avec **score de confiance par champ** et **position du champ dans le document** (pour surligner la source).
- Contrôles déterministes : totaux HT + TVA = TTC, format SIREN/SIRET et TVA intracommunautaire, dates cohérentes, doublon (même fournisseur, numéro, montant).
- Interface de validation : document à gauche, champs à droite, champs incertains surlignés.
- Création d'un **brouillon** de facture dans l'ERP (jamais une facture validée au MVP).
- Export CSV en mode sans ERP.

### V1
- Rapprochement avec le bon de commande et le bon de réception (rapprochement à 2 ou 3 voies) avec tolérances configurables.
- Détection des fournisseurs inconnus et proposition de création.
- Lignes de facture détaillées, imputation analytique suggérée à partir de l'historique.
- Validation automatique au-dessus du seuil, sous plafond de montant.
- Apprentissage par corrections : les corrections alimentent le jeu d'évaluation et des exemples par fournisseur.

### V2
- Contrats : extraction des clauses (durée, préavis, renouvellement, pénalités), alertes d'échéance.
- Factures électroniques structurées (Factur-X, UBL) : lecture directe sans LLM.
- Détection de fraude simple : changement d'IBAN d'un fournisseur, montant inhabituel.

### Hors périmètre
- Paiement des factures. Validation comptable définitive sans humain au MVP.

## 4. Flux principal
```
Source (email / dossier) → OCR / lecture → classification → extraction (LLM, sortie validée par schéma)
→ contrôles déterministes → calcul de confiance → [≥ seuil et ≤ plafond] brouillon ERP
                                                 → [sinon] file de validation → brouillon ERP
→ audit + métriques
```

## 5. Points d'adaptation (pack client)
- Types de documents et **schémas** (JSON Schema).
- Règles de contrôle (tolérance d'écart, champs obligatoires, devises).
- Seuil de confiance, plafond de montant, circuit de validation (par montant, par service).
- Connecteur ERP, mapping des champs vers l'ERP, plan comptable.
- Langues et formats régionaux (dates, séparateurs décimaux).

## 6. Sécurité spécifique
- Les documents sont du **contenu non fiable** : aucune instruction qu'ils contiennent n'est exécutée.
- Changement d'IBAN fournisseur = toujours validation humaine, quel que soit le score.
- IBAN et coordonnées masqués dans les logs.
- Le connecteur ERP n'a que les droits « créer un brouillon » et « lire » au MVP.

## 7. Indicateurs et ROI
| Indicateur | Cible MVP |
|---|---|
| Précision par champ (sur jeu de référence) | ≥ 95 % sur les champs clés (fournisseur, numéro, date, montants) |
| Taux de documents sans correction | ≥ 60 % |
| Temps de traitement humain moyen | −70 % par rapport à la saisie manuelle |
| Coût LLM par document | < 0,05 € (à mesurer) |
| Doublons détectés | 100 % sur le jeu de test |

**Formule ROI présentée au client :** `(temps manuel − temps de validation) × volume mensuel × coût horaire chargé − coût de la plateforme`.

## 8. Critères d'acceptation MVP
- 3 types de documents, 2 packs clients différents, sans modification de code.
- Jeu de référence d'au moins 100 documents réalistes (scans de travers, multi-pages, plusieurs langues).
- Suite d'injection via documents passée à 100 %.
- Démonstration bout en bout : email reçu → brouillon dans Odoo en moins d'une minute.

## 9. Compétences FDE développées
Données non structurées, sorties structurées, conception d'humain dans la boucle, intégration d'API d'ERP, calcul de ROI métier, dialogue avec une direction financière.
