# 16 — Offre commerciale et SaaS

> Ajouté le 2026-12-11. Décision D21 : **les deux modèles, le déploiement dédié d'abord**. Le SaaS mutualisé est cadré ici et construit après les produits E et F.

## 1. Deux modèles

| | Déploiement dédié | SaaS mutualisé |
|---|---|---|
| Cible | Groupes multi-BU, ETI, secteurs régulés | PME, équipes, BU qui veulent essayer seules |
| Mise en route | FDE, moins de 10 jours ouvrés ([09](09-methodologie-client.md)) | Libre-service, sources connectées en moins de 15 minutes |
| Hébergement | Chez le client ou cloud de son choix (profil souverain possible) | Cloud européen souverain (OVHcloud ou Scaleway), une région UE |
| Configuration | Pack complet, surcharges par UO | Pack modèle par forfait, réglages dans l'interface |
| Modèles | Ceux du client, y compris locaux | Modèles UE par défaut (Mistral), autres sur option |

Le code est le même : le SaaS est un déploiement dont chaque **locataire** est une organisation, racine de son propre arbre d'UO.

## 2. Offre du déploiement dédié
- **Pilote** forfaitaire (4 à 6 semaines) : cadrage, mesure de départ, un produit en observation puis en brouillons, ROI mesuré.
- **Abonnement** par produit et par BU active, dégressif au nombre de BU.
- **Coûts LLM** refacturés au réel ou inclus dans un volume de crédits : la passerelle mesure déjà le coût par UO, produit et utilisateur.
- Options : hébergement souverain, support étendu, intégration d'un connecteur spécifique.

## 3. SaaS mutualisé
- **Multi-locataire** : isolation par locataire en base (sécurité au niveau des lignes de Postgres, et schéma dédié pour les forfaits les plus élevés), stockage et secrets par locataire, tests d'isolation entre locataires en CI (même exigence que l'isolation entre UO : 0 fuite).
- **Inscription et essai** : création d'organisation, invitation des membres, SSO (Google, Microsoft) ; essai gratuit borné en crédits.
- **Mise en route en 15 minutes** : connexion des sources (boîte mail, CRM, dossier), puis **diagnostic de préparation des données** affiché tout de suite (part de factures électroniques, doublons, fournisseurs ou contacts inconnus, champs manquants du CRM).
- **Forfaits** (montants à fixer après le pilote) : Gratuit, Pro, Entreprise, Échelle ; nombre de membres, d'agents et de crédits IA inclus ; agents et crédits supplémentaires en option.
- **Crédits IA** : un crédit correspond à un coût LLM mesuré par la passerelle ; budget par locataire avec coupure (fonction existante).
- **Facturation** : Stripe (abonnements, crédits, factures conformes) ; la facture du client est elle-même une facture électronique conforme à la réforme 2026.
- **Programme partenaires** : intégrateurs et cabinets, avec un partage de revenus sur les clients apportés (taux à fixer).
- **Centre de confiance public** : hébergement, sous-traitants, non-entraînement des modèles sur les données, chiffrement, journalisation, conservation, contact DPO, issu de [02](02-securite-conformite.md).

## 4. Conformité propre au SaaS
- Contrat de sous-traitance (article 28 du RGPD) standard ; liste des sous-traitants publiée ; notification des violations.
- Les données d'un locataire ne servent jamais à un autre (ni mémoire, ni évaluation, ni exemples).
- Visée de certification : ISO 27001, puis SecNumCloud via l'hébergeur si le secteur public est ciblé.

## 5. Critères d'acceptation du SaaS
- Une organisation s'inscrit, connecte une boîte de factures et obtient son diagnostic en moins de 15 minutes, chronométré.
- Suite d'isolation entre locataires à 100 %.
- Crédits décomptés au centime près contre le registre des coûts de la passerelle.
