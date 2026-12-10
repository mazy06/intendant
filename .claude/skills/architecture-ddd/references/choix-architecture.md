# ADR-001 — Style d'architecture de la plateforme

- **Statut :** accepté
- **Date :** 2026-12-09

## Contexte
- Un développeur, environ 10 h par semaine, un calendrier à tenir.
- Déploiement chez des clients variés, y compris on-prem ou isolé : la simplicité opérationnelle compte.
- Le cœur de la valeur est de brancher des systèmes hétérogènes par client et par BU, et de garder le métier stable.
- 4 produits qui partagent un socle mais doivent pouvoir être activés indépendamment par BU.
- Exigences fortes de testabilité (TDD, évaluations) et de sécurité.

## Options étudiées

| Option | Pour | Contre | Verdict |
|---|---|---|---|
| Couches classiques (présentation, métier, données) | Simple, connue | Le métier dépend de la base et des frameworks ; brancher un autre ERP touche le métier | Écartée |
| Microservices par produit | Déploiement et montée en charge indépendants | Coût opérationnel énorme pour un développeur, réseau, cohérence distribuée, déploiement on-prem complexe | Écartée (prématurée) |
| Architecture orientée événements généralisée | Découplage fort | Complexité de débogage, infrastructure de messagerie à opérer | Écartée comme style global ; événements de domaine en interne |
| Clean Architecture stricte (4 cercles, use case interactors, presenters) | Très découplée | Beaucoup de cérémonie (presenters, boundaries) pour peu de gain en Python | Trop lourde |
| **Monolithe modulaire + hexagonal par contexte + DDD ciblé** | Un déploiement, frontières vérifiées, adaptateurs interchangeables, domaine testable sans IO | Discipline nécessaire pour tenir les frontières | **Retenue** |

## Décision
1. **Monolithe modulaire** découpé en contextes métier (`organisation`, `documents`, `donnees`, `connaissances`, `gouvernance`) plus `shared_kernel`, `socle` et `bootstrap`.
2. **Hexagonal dans chaque contexte** : `domain`, `application` (cas d'usage et ports), `infrastructure` (adaptateurs), `entrypoints`.
3. **Communication entre contextes** : appel de l'API publique (`<contexte>.public`) pour les requêtes synchrones ; **événements de domaine** publiés en mémoire pour les réactions (audit, notifications, gouvernance). Pattern *outbox* seulement quand un événement doit survivre à un crash (webhooks, actions externes).
4. **DDD tactique** riche dans `documents`, `organisation`, `gouvernance` ; plus léger dans `donnees` et `connaissances` où la logique est surtout de la configuration et de l'orchestration.
5. **Injection de dépendances** par constructeur, câblage dans `bootstrap/` ; pas de conteneur d'injection tant que le câblage manuel reste lisible.
6. **Frontières vérifiées** par `import-linter` et des tests `grimp` en CI.

## Conséquences
- Positives : un adaptateur par système client, domaine testable en millisecondes, extraction future d'un contexte possible, une seule image à déployer.
- Négatives : un peu plus de fichiers et d'indirections ; nécessité de faux adaptateurs et de tests de contrat ; discipline sur l'API publique.
- Revue : si un contexte doit monter en charge séparément (par exemple ingestion massive de documents), réévaluer l'extraction de ce contexte seul.
