---
name: workflow-developpement
description: Déroulé obligatoire de toute tâche de développement sur la plateforme d'agents IA (socle, produits A Documents, B Données, C Connaissances et demandes, D Gouvernance, multi-BU) - de la Definition of Ready à la Definition of Done, en enchaînant BDD, TDD, refactoring SOLID et clean code, tests d'architecture et quality gate SonarQube. Utilise ce skill dès qu'on te demande d'implémenter, corriger, refactorer ou ajouter une fonctionnalité, une user story, un ticket, un connecteur, un cas d'usage ou un test dans ce projet, même si la demande ne mentionne ni DoR ni DoD, et aussi pour rédiger ou vérifier une user story, découper un ticket ou préparer une pull request.
---

# Workflow de développement

Ce skill orchestre le travail. Les autres skills du projet portent le détail :

| Étape | Skill à consulter |
|---|---|
| Où placer le code, quel contexte métier, quelle couche | `architecture-ddd` |
| Écrire les scénarios et les tests d'abord | `tdd-bdd` |
| Écrire et refactorer le code (SOLID, clean code, KISS, patterns, Big O) | `qualite-code` |
| Vérifier automatiquement (ruff, mypy, import-linter, tests d'architecture, SonarQube) | `controles-qualite` |

Le dossier de cadrage du projet (`docs/cadrage/` ou `cadrage/`) contient la vision, les fiches produits, la sécurité et le registre des décisions. Consulte la fiche produit concernée avant de coder : elle donne le périmètre, les critères d'acceptation et les menaces à couvrir.

## Pourquoi ce déroulé
Le projet doit être déclinable chez plusieurs clients et BU sans modifier le cœur, sûr par défaut et prouvé par des mesures. Un code écrit vite sans tests ni frontières claires devient impossible à décliner. Ce déroulé coûte un peu plus au début de chaque tâche et évite des semaines de reprise.

## Les 8 étapes

### 1. Vérifier la Definition of Ready
Avant d'écrire du code, vérifie que la tâche est prête avec la checklist de [references/definition-of-ready.md](references/definition-of-ready.md). Si un point manque (critères d'acceptation flous, impact multi-BU inconnu, données de test absentes), signale-le et propose de compléter la story plutôt que de deviner : une hypothèse silencieuse devient un bug de spécification.

Si la story est trop grosse (plus de 3 jours estimés, ou plusieurs produits touchés), propose un découpage vertical : chaque morceau livre une valeur testable de bout en bout.

### 2. Situer le travail dans l'architecture
Identifie le contexte métier (`organisation`, `documents`, `donnees`, `connaissances`, `gouvernance`, `shared_kernel`, `socle`) et la couche (`domain`, `application`, `infrastructure`, `entrypoints`). Le skill `architecture-ddd` donne les règles de dépendance. Si la tâche oblige à faire dépendre deux contextes l'un de l'autre autrement que par leur API publique, arrête-toi : c'est une décision d'architecture à inscrire dans un ADR, pas un détail d'implémentation.

### 3. Écrire les scénarios BDD
Traduis chaque critère d'acceptation en scénario Gherkin en français (voir `tdd-bdd`). Les scénarios décrivent le comportement métier, pas l'interface. Ils échouent tant que la fonctionnalité n'existe pas.

### 4. Boucle TDD
Pour chaque comportement : un test qui échoue (rouge), le code minimal pour le faire passer (vert), puis refactoring. Commence par le domaine, puis la couche application avec des faux adaptateurs, puis les adaptateurs réels avec leurs tests de contrat. Passe en revue les cas limites du skill `tdd-bdd` (donnée manquante, rejeu, traitements simultanés, autre UO, bornes, échec externe) : ce sont eux qui distinguent un prototype d'un outil déployable.

Va jusqu'au bout de la tranche verticale. Un domaine et un cas d'usage testés uniquement avec des faux dans `tests/` ne sont pas encore utilisables : livre au moins un adaptateur de chaque port dans `infrastructure/` (l'adaptateur réel, ou à défaut un adaptateur en mémoire de production qui passe la suite de contrat) et le câblage dans `bootstrap/`. Si l'adaptateur réel est hors de portée (pas de base, pas de serveur), écris son squelette avec ses tests de contrat marqués à ignorer et dis-le dans le bilan.

### 5. Refactorer
Une fois vert, améliore le code avec `qualite-code` : noms, responsabilités, duplication, complexité algorithmique. N'introduis un design pattern que s'il résout un problème présent (deuxième variante réelle, point d'extension prévu par la fiche produit). KISS d'abord.

### 6. Lancer les contrôles
```bash
make check
```
Cette commande enchaîne formatage, lint, typage strict, tests d'architecture, tests unitaires, BDD et couverture (voir `controles-qualite`). Si l'outillage ne peut pas être installé, `controles-qualite` fournit un exécuteur de secours : ne le réécris pas. Corrige la cause, pas le symptôme : ne désactive pas une règle et n'ajoute pas un `# noqa` ou `# type: ignore` sans justification écrite dans le code.

### 7. Vérifier la Definition of Done
Passe la checklist de [references/definition-of-done.md](references/definition-of-done.md) point par point. Indique explicitement à l'utilisateur ce qui n'a pas pu être vérifié (par exemple l'analyse SonarQube si le serveur n'est pas disponible localement) au lieu de le passer sous silence.

### 8. Préparer le commit ou la pull request
Messages de commit au format Conventional Commits, en français pour la description :
```
feat(documents): détecter les doublons de factures par fournisseur et numéro

Index de hachage sur (fournisseur, numéro, montant normalisé) : O(n) au lieu de O(n²).
Scénarios BDD « Facture en double » ajoutés.

Refs: A-12
```
Types : `feat`, `fix`, `refactor`, `test`, `docs`, `build`, `ci`, `perf`, `chore`. La portée est le contexte métier ou `socle`.

La description de pull request reprend : objectif, story liée, décisions prises, résultats des contrôles, points non vérifiés, et la checklist DoD cochée.

## Quand on te demande « juste un petit correctif »
Le déroulé s'applique quand même, en version courte : un test qui reproduit le bug d'abord, le correctif, `make check`, puis la DoD. Un bug sans test de non-régression reviendra.

## Rapport de fin de tâche
Termine chaque tâche par un court bilan, avec ces rubriques :
- **Fait** : comportements livrés et fichiers principaux.
- **Contrôles** : la commande exacte pour relancer les tests et son résultat chiffré, puis chaque contrôle de `make check` marqué passé, échoué ou non lancé. Le lecteur doit pouvoir reproduire, pas seulement te croire.
- **Definition of Done** : les points non satisfaits ou non vérifiables, et pourquoi.
- **Questions métier** : les hypothèses prises faute de réponse, formulées pour être tranchées en une phrase.
- **Dette** : ce qui reste, avec un ticket proposé pour chaque élément.

Reste bref : un bilan que personne ne lit ne protège de rien.
