---
name: controles-qualite
description: Contrôles automatiques de qualité de la plateforme d'agents IA - tests d'architecture en Python (équivalent d'ArchUnit avec import-linter et grimp), SonarQube et son quality gate, ruff, mypy strict, couverture, pip-audit, pre-commit, Makefile et CI. Utilise ce skill pour installer ou modifier l'outillage qualité, lancer make check, interpréter une erreur de lint, de typage, d'architecture ou du quality gate SonarQube, ajouter une règle d'architecture après un ADR, configurer la CI, ou quand quelqu'un propose de désactiver une règle - même si la demande dit seulement « le build est rouge » ou « Sonar râle ».
---

# Contrôles qualité

## Vue d'ensemble

| Contrôle | Outil | Ce qu'il garantit | Bloquant |
|---|---|---|---|
| Formatage | `ruff format` | Style uniforme, aucun débat | Oui |
| Lint | `ruff check` (règles larges, voir `pyproject`) | Bugs fréquents, complexité, sécurité de base (règles `S`), pièges de performance (`PERF`), arguments booléens (`FBT`) | Oui |
| Typage | `mypy --strict` | Contrats explicites, moins de `None` surprises | Oui |
| Architecture | `lint-imports` (import-linter) + `tests/architecture` (grimp) | Couches hexagonales, domaine sans framework, contextes reliés par leur API publique : **l'équivalent d'ArchUnit** | Oui |
| Tests | `pytest` (unit, contract, bdd, security) | Comportement | Oui |
| Couverture | `pytest-cov`, branches | ≥ 85 % global, ≥ 90 % domaine, ≥ 80 % nouveau code | Oui |
| Dépendances | `pip-audit` | Pas de vulnérabilité connue critique | Oui en CI |
| Secrets | `gitleaks` | Aucun secret commité | Oui |
| Analyse globale | **SonarQube** | Bugs, vulnérabilités, hotspots, duplication, dette, complexité cognitive, suivi dans le temps | Quality gate bloquant en CI |
| Performance | `pytest-benchmark` | Pas de régression sur les chemins critiques | En CI planifiée |
| Front : lint et format | ESLint (`angular-eslint`), Prettier, TypeScript `strict` | Mêmes exigences que ruff et mypy côté Python | Oui |
| Front : tests | `ng test` (runner de la version d'Angular installée), Playwright pour quelques parcours de bout en bout | Comportement des écrans critiques (validation de facture, recherche) | Oui (unitaires), CI planifiée (bout en bout) |
| Front : dépendances | `npm audit --audit-level=high` | Pas de vulnérabilité connue élevée | Oui en CI |
| Front : contrat d'API | Régénération du client depuis l'OpenAPI puis `git diff --exit-code` | Le client TypeScript correspond à l'API réelle | Oui |

## Installer l'outillage
Les modèles prêts à copier sont dans `assets/` :

| Modèle | Destination dans le dépôt |
|---|---|
| [assets/pyproject-qualite.toml](assets/pyproject-qualite.toml) | Fusionner dans `pyproject.toml` |
| [assets/importlinter.ini](assets/importlinter.ini) | `.importlinter` |
| [assets/test_architecture.py](assets/test_architecture.py) | `tests/architecture/test_architecture.py` |
| [assets/sonar-project.properties](assets/sonar-project.properties) | `sonar-project.properties` |
| [assets/pre-commit-config.yaml](assets/pre-commit-config.yaml) | `.pre-commit-config.yaml` |
| [assets/Makefile](assets/Makefile) | `Makefile` |
| [assets/ci-qualite.yml](assets/ci-qualite.yml) | `.github/workflows/qualite.yml` |

Les versions des outils ne sont pas figées dans ces modèles : épingle-les à l'installation (`uv add --dev …`, `pre-commit autoupdate`) et vérifie la syntaxe propre à chaque version (notamment les propriétés SonarQube d'import des rapports ruff et mypy).

## Commandes
```bash
make check        # tout ce qui est bloquant, en local, dans l'ordre du plus rapide au plus lent
make fmt          # formate et corrige automatiquement ce qui peut l'être
make arch         # contrôles d'architecture seuls
make test         # tests unitaires, contrat, BDD, sécurité (sans intégration)
make test-all     # y compris intégration en conteneurs
make sonar        # rapports + analyse SonarQube (serveur local ou distant)
make bench        # benchmarks de performance
make check-front  # lint, typage, tests et audit du front Angular, contrat d'API à jour
```

### Quand l'outillage ne peut pas être installé
Commence toujours par `uv sync`. S'il échoue (pas de réseau, installation interdite), ne réécris pas un exécuteur de tests : c'est long et ça crée de la dette. Utilise celui du skill, qui fait tourner sans pytest les tests écrits normalement en style pytest (fixtures, `parametrize`, `raises`, classes `unittest`) :
```bash
python3 <chemin-du-skill>/scripts/run_tests_stdlib.py tests --src src
```
Il ignore proprement les fichiers qui ont besoin d'un outil absent (pytest-bdd, Hypothesis, grimp). Écris quand même les tests pour les vrais outils : ils tourneront en CI. Dans le bilan DoD, donne la commande exacte utilisée et la liste des contrôles non lancés (ruff, mypy, lint-imports, pytest-bdd, couverture, SonarQube) : un contrôle non lancé n'est pas un contrôle réussi.

## Tests d'architecture (équivalent ArchUnit)
Deux niveaux complémentaires :
1. **`.importlinter`** : contrats déclaratifs.
   - Couches de chaque contexte : `entrypoints` → `infrastructure` → `application` → `domain`.
   - `entrypoints` n'importe pas `infrastructure` (injection depuis `bootstrap/`).
   - Le domaine n'importe aucun framework (FastAPI, SQLAlchemy, Pydantic, httpx, SDK LLM) ni le `socle`.
   - `shared_kernel` n'importe rien du reste de la plateforme.
   - `langgraph` et `langchain_core` ne sont importés ni par le domaine, ni par l'application, ni par les entrypoints : seulement par `infrastructure/orchestration/` et le `socle` (checkpointer).
   - Aucun module n'importe les classes de modèles de LangChain (`langchain_openai`, `langchain_anthropic`, `langchain_mistralai`, `langchain_aws`, `langchain_community`) : les appels aux modèles passent par la passerelle LLM.
2. **`tests/architecture/test_architecture.py`** (grimp) : règles plus fines qu'import-linter n'exprime pas simplement.
   - Un contexte n'importe un autre contexte **que** par `autre_contexte.public`.
   - Seul `bootstrap` importe des adaptateurs d'infrastructure d'autres modules.
   - Les ports sont des `Protocol`.

Quand un ADR change une règle, mets à jour **dans la même PR** l'ADR, `.importlinter` et les tests d'architecture. Une règle d'architecture qui n'est pas vérifiée automatiquement finit toujours par être contournée.

## SonarQube

### Quality gate du projet (sur le nouveau code)
| Condition | Seuil |
|---|---|
| Nouveaux bugs | 0 |
| Nouvelles vulnérabilités | 0 |
| Security hotspots revus | 100 % |
| Couverture du nouveau code | ≥ 80 % |
| Duplication du nouveau code | ≤ 3 % |
| Notes fiabilité, sécurité, maintenabilité | A |

Règle complémentaire à activer dans le profil Python : complexité cognitive ≤ 15 par fonction.

### Lancer localement
```bash
docker run -d --name sonarqube -p 9000:9000 sonarqube:community   # une fois
make sonar SONAR_HOST_URL=http://localhost:9000 SONAR_TOKEN=…
```
Le token est fourni par variable d'environnement, jamais commité. Si aucun serveur n'est disponible, dis-le clairement dans le rapport de fin de tâche : l'analyse tournera en CI.

### Traiter un problème signalé
1. Lire la règle et son explication dans SonarQube.
2. Corriger la cause.
3. Seulement si c'est un faux positif avéré : le marquer comme tel dans SonarQube avec un commentaire, jamais par exclusion globale.
4. Un security hotspot se **revoit** (sûr ou à corriger), il ne s'ignore pas.

## Quand une règle bloque
- Comprends d'abord ce qu'elle protège. Une erreur de complexité signale presque toujours une fonction à découper ; une erreur d'architecture, une dépendance à inverser par un port.
- Une exception locale (`# noqa: RÈGLE` ou `# type: ignore[code]`) exige un commentaire sur la même ligne ou juste au-dessus expliquant pourquoi, et reste rare.
- Ne modifie jamais un seuil, une exclusion ou un contrat d'architecture pour faire passer un build sans l'accord explicite de l'utilisateur et un ADR.
