# Morphic

> *Enterprise AI that takes the shape of your organization.*

Infrastructure d'agents IA qui s'adapte à chaque organisation.

Dépôt et distribution : `morphic-ai` ; paquet Python et commande : `morphic`.

Socle commun et 4 produits métier (Documents, Données, Connaissances et demandes, Gouvernance), déclinés chez chaque client et dans chaque BU par **configuration héritée**, sans modifier le cœur du code. Le dossier de cadrage complet est dans [`cadrage/`](cadrage/README.md).

## État d'avancement

| Bloc | Story | État |
|---|---|---|
| 1a Fondations | S0 Dépôt, outillage qualité, ADR | ✅ |
| 1a Fondations | S1 Configuration effective d'une UO | ✅ |
| 1a Fondations | S2 Schéma du pack et références de secrets | ✅ |
| 1a Fondations | S3 à S8 | À faire, voir [docs/stories/1a-fondations.md](docs/stories/1a-fondations.md) |

## Démarrer

```bash
uv sync
uv run morphic pack validate packs/exemple-groupe
uv run morphic pack resolve packs/exemple-groupe --ou exemple-deutschland/bu-equipements
```

`resolve` affiche chaque paramètre effectif et le fichier qui l'a fixé ; avec `--secrets`, il résout les références de secrets (`env://`, `vault://`) et les affiche masquées. `validate` refuse (code de sortie 1) un pack qui ne respecte pas son JSON Schema, contient une référence de secret mal formée, ou dont une BU assouplit une règle de sécurité du groupe ou modifie une valeur verrouillée.

## Qualité

```bash
make check   # ruff, mypy --strict, contrats d'architecture, tests et couverture, pip-audit
```

Les règles de développement (DoR, BDD, TDD, architecture hexagonale, contrôles) sont décrites dans les skills du dépôt, sous [`.claude/skills/`](.claude/skills/).

## Architecture

Monolithe modulaire, hexagonal par contexte métier ([ADR-0001](docs/adr/0001-monolithe-modulaire-hexagonal.md)) ; orchestration LangGraph cantonnée à l'infrastructure ([ADR-0002](docs/adr/0002-langgraph-pour-l-orchestration.md)) ; règles de fusion de la configuration déclarées ([ADR-0003](docs/adr/0003-politique-de-fusion-declarative.md)) ; secrets passés par référence ([ADR-0004](docs/adr/0004-secrets-par-reference.md)).

```
src/morphic/
├── shared_kernel/   socle/   bootstrap/
└── organisation/    # UO, configuration hiérarchique (domain, application, infrastructure, entrypoints)
packs/exemple-groupe/  # pack de démonstration : 3 BU, 2 pays
tests/                 # unit, contract, bdd (Gherkin en français), architecture
```

## Licence
Apache 2.0.
