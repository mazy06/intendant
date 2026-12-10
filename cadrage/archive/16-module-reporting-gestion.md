# 16 — Module Reporting de gestion et consolidation entre BU

## 1. Problème et valeur
Chaque mois, les contrôleurs de gestion de chaque BU extraient des chiffres de systèmes différents, les retraitent dans des tableurs, rédigent des commentaires d'écarts, puis le groupe consolide. Le processus prend des jours, les définitions divergent entre BU et les commentaires arrivent trop tard pour décider.

**Valeur :** des rapports mensuels produits automatiquement par BU et consolidés au niveau groupe, avec des définitions d'indicateurs communes et des **commentaires d'écarts pré-rédigés** que les contrôleurs relisent et complètent. La clôture et les décisions gagnent des jours.

## 2. Utilisateurs
Contrôleurs de gestion BU et groupe, directeurs de BU, direction générale, direction financière.

## 3. Périmètre fonctionnel

### MVP
- Indicateurs définis **une seule fois** dans la couche sémantique groupe (réutilise celle du module Copilote) et mappés vers les sources de chaque BU.
- Collecte automatique des données par BU via les connecteurs ; contrôle de complétude et de cohérence (BU manquante, variation anormale).
- Rapport par BU et rapport consolidé : tableaux, graphiques, comparaison budget / réalisé / année précédente.
- **Commentaires d'écarts générés** à partir des données détaillées (« la marge baisse de 2 points, principalement sur la gamme X en Allemagne »), chaque affirmation reliée au chiffre qui la justifie.
- Circuit de validation : brouillon → relecture par le contrôleur de la BU → consolidation → diffusion.
- Export PowerPoint, PDF ou Excel selon les gabarits du groupe.

### V1
- Conversion de devises au taux du groupe, retraitements inter-sociétés simples.
- Questions de suivi sur le rapport (« détaille la baisse en Allemagne ») via le Copilote.
- Planification et diffusion par rôle (chaque directeur reçoit son périmètre).

### V2
- Prévisions simples et alertes sur les tendances.
- Rapports opérationnels non financiers (qualité, RH agrégé, sécurité).

### Hors périmètre
- Consolidation statutaire et comptes officiels. Remplacement de l'outil de consolidation du groupe.

## 4. Points d'adaptation
Indicateurs et définitions, mapping par BU, calendrier de clôture, gabarits, circuit de validation, devises, langues de diffusion.

## 5. Sécurité spécifique
- Données financières non publiées : niveau de confidentialité élevé, diffusion restreinte, journal de consultation.
- Les plans de données régionaux remontent des **agrégats** au niveau groupe.
- Aucun chiffre généré par le LLM : tous les chiffres viennent des requêtes ; le LLM ne rédige que les commentaires, vérifiés par rapprochement automatique avec les chiffres.

## 6. Indicateurs
| Indicateur | Cible MVP |
|---|---|
| Chiffres du rapport identiques à la source | 100 % |
| Commentaires d'écarts acceptés avec modifications mineures | ≥ 60 % |
| Délai de production du rapport consolidé | −50 % |
| Définitions d'indicateurs harmonisées entre BU | 100 % des indicateurs du rapport |

## 7. Compétences FDE développées
Contrôle de gestion et clôture, harmonisation de définitions entre entités, génération de livrables pour une direction générale, dialogue avec des directions financières.
