# 12 — Module Console d'administration et de gouvernance

## 1. Problème et valeur
Dans un groupe multi-BU, les initiatives IA se multiplient sans visibilité : qui utilise quoi, avec quelles données, quel modèle, quel coût, quels risques ? Sans console, le passage à l'échelle est bloqué par la sécurité, la conformité et la direction financière.

**Valeur :** un point de contrôle unique pour activer, configurer, surveiller et suspendre les modules dans chaque BU, avec les preuves attendues par la sécurité et la conformité. **C'est le module qui rend la plateforme vendable à un grand groupe.**

## 2. Utilisateurs

| Persona | Besoin |
|---|---|
| Centre d'excellence IA du groupe | Catalogue, règles verrouillées, modèles autorisés, vision globale |
| Référent IA de BU | Activer et configurer dans son périmètre |
| RSSI / DPO | Inventaire des traitements, preuves, incidents, flux de données |
| Contrôle de gestion | Coûts par BU et par module, refacturation |
| Auditeur | Journal d'audit, historique des changements |

## 3. Périmètre fonctionnel

### MVP
- Arbre des UO avec configuration effective et **origine de chaque valeur** (vue de `cli pack resolve`).
- Catalogue des modules avec statut par UO (disponible, pilote, actif, suspendu).
- Gestion des rôles par UO, administration déléguée.
- **Kill switch** par module, par outil et par UO.
- Tableau de bord : usage, coût, qualité (scores d'évaluation), file de validation, incidents.
- Consultation et export du journal d'audit.

### V1
- Circuit d'activation : demande d'une BU → vérifications automatiques (évaluations, profil réglementaire, AIPD si requise) → validation par le comité → activation tracée.
- Modification de configuration par l'interface avec **revue et versionnement** (équivalent d'une pull request : proposition, diff, validation, déploiement, retour arrière).
- Budgets hiérarchiques, alertes, export de refacturation.
- **Registre des traitements IA** généré automatiquement : finalité, données, modèles, sous-traitants, région, durées de conservation.

### V2
- Inventaire des agents et usages d'IA **hors plateforme** déclarés par les BU (IA fantôme).
- Comparaison inter-BU et promotion des bonnes pratiques en modèles groupe.
- Rapports de conformité prêts à l'emploi (AI Act, ISO 42001).

## 4. Points d'adaptation
Types d'UO, rôles et périmètres d'administration, circuit d'activation, indicateurs affichés, profils réglementaires.

## 5. Sécurité spécifique
- La console est la cible la plus sensible : authentification forte obligatoire, sessions courtes, actions critiques avec double validation (désactivation de l'audit impossible, modification de règle verrouillée réservée au groupe).
- Toute modification de configuration est versionnée et réversible.

## 6. Indicateurs
| Indicateur | Cible |
|---|---|
| Temps d'activation d'un module dans une nouvelle BU | < 2 jours |
| Usages d'IA inventoriés dans le registre | 100 % des modules actifs |
| Délai d'exécution du kill switch | < 1 minute |

## 7. Compétences FDE développées
Gouvernance de l'IA à l'échelle, dialogue avec RSSI, DPO et directions financières, conception d'outils d'administration.
