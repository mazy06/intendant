# 06 — Produit D. Gouvernance

> Regroupe les anciens modules Évaluations et Console de gouvernance (archivés dans [archive/](archive/)). **Construit en même temps que le produit A**, en version minimale, puis enrichi.

## 1. Problème et valeur
Les organisations bloquent la mise en production de l'IA faute de preuves (est-ce que ça marche ? est-ce que ça régresse ?) et de contrôle (qui utilise quoi, avec quelles données, pour quel coût, comment couper ?).

**Valeur :** des décisions de mise en production fondées sur des chiffres et un point de contrôle unique par BU. C'est ce qui transforme un prototype en outil d'entreprise et rend la plateforme acceptable par la sécurité, la conformité et la finance.

## 2. Deux briques

### 2.1 Évaluations
- Jeux de référence versionnés par produit, par pack et par UO (JSONL).
- Évaluateurs **déterministes** (égalité de champs, tolérances, résultat SQL identique, présence de citations), **LLM juge** avec grille explicite calibré sur un échantillon noté par un humain, et **sécurité** (injection, fuite, isolation entre UO).
- CLI et CI : `cli eval run --pack exemple --produit documents`.
- **Porte de mise en production** : échec si un score passe sous le seuil ou régresse au-delà d'une tolérance.
- Rapport comparatif entre deux versions (prompt, modèle) : qualité, coût, latence, **ventilés par langue et par UO**.
- **Fin de vie des modèles** : tout changement de modèle, y compris imposé par le fournisseur, déclenche l'évaluation complète.

### 2.2 Console
- Arbre des UO, configuration effective et origine de chaque valeur.
- Statut des produits par UO ; **kill switch** par produit, par outil et par UO.
- Usage, coût, qualité, file de validation, incidents.
- Consultation et export du journal d'audit.

## 3. Utilisateurs
Toi et l'IT du client (évaluations) ; centre d'expertise IA du groupe ; référents de BU ; RSSI et DPO ; contrôle de gestion ; auditeurs.

## 4. Périmètre

### Noyau (minimal)
- Harness d'évaluation déterministe + suite de sécurité, porte en CI.
- Console en lecture : arbre des UO, configuration effective, coûts par UO, kill switch, audit.

### Extension
- LLM juge calibré, rapports comparatifs, tableaux de bord, alertes.
- Circuit d'activation d'un produit dans une BU, budgets hiérarchiques, refacturation.
- **Registre des traitements IA** généré automatiquement (finalité, données, modèles, sous-traitants, région, conservation).
- Application à `workflow-agent` comme premier « client » interne.

### Backlog
- Évaluation en ligne par échantillonnage, tests A/B, inventaire des usages d'IA hors plateforme, comparaisons inter-BU, rapports de conformité prêts à l'emploi.

## 5. Sécurité
- La console est la cible la plus sensible : authentification forte, sessions courtes, double validation des actions critiques.
- L'audit ne peut pas être désactivé depuis l'application.
- Les jeux de référence issus de données réelles sont **anonymisés** avant intégration, avec accès restreint.

## 6. Indicateurs (hypothèses à vérifier)

| Indicateur | Hypothèse cible |
|---|---|
| Produits actifs couverts par un jeu de référence | 100 % |
| Accord LLM juge / humain | ≥ 85 % sur l'échantillon de calibration |
| Durée d'une évaluation complète en CI | < 15 min |
| Délai d'effet du kill switch | < 1 min |
| Temps d'activation d'un produit dans une nouvelle BU | < 2 jours |

## 7. Compétences FDE développées
Méthodologie d'évaluation, observabilité, gouvernance de l'IA, argumentation chiffrée face à un comité, dialogue avec RSSI, DPO et finance.
