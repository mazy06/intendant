# Makefile — commandes qualité de la plateforme.
.PHONY: install fmt lint type arch test test-all cov reports sonar audit bench einvoices check check-front api-client openapi up up-langfuse down

install:
	uv sync --all-extras
	uv run pre-commit install

fmt:
	uv run ruff format src tests scripts
	uv run ruff check --fix src tests scripts

lint:
	uv run ruff format --check src tests scripts
	uv run ruff check src tests scripts

type:
	uv run mypy src

arch:
	uv run lint-imports
	uv run pytest -m architecture -q

test:
	uv run pytest -m "unit or contract or bdd or security"

test-all:
	uv run pytest -m ""

cov:
	uv run pytest -m "unit or contract or bdd or security" --cov --cov-branch --cov-report=term-missing

# Exception temporaire : orjson 3.13.0 (dépendance de langgraph et langsmith) a quatre
# alertes sans version corrigée publiée. À retirer dès qu'elle existe, voir l'issue #58.
ORJSON_SANS_CORRECTIF = PYSEC-2026-4403 PYSEC-2026-4404 PYSEC-2026-4405 PYSEC-2026-4406

audit:
	uv run pip-audit $(addprefix --ignore-vuln ,$(ORJSON_SANS_CORRECTIF))

bench:
	uv run pytest -m slow tests/performance --benchmark-only

# Factures électroniques du groupe fictif validées par KoSIT (EN 16931, XRechnung) ; docker requis.
einvoices:
	rm -rf .cache/demo-kosit
	uv run intendant demo generate --profile eti-standard --seed 42 --out .cache/demo-kosit
	scripts/valider-factures-electroniques.sh .cache/demo-kosit

reports:
	mkdir -p reports
	uv run ruff check src tests --output-format json --output-file reports/ruff.json || true
	uv run mypy src --show-column-numbers --show-error-codes --no-pretty > reports/mypy.txt || true
	uv run pytest -m "unit or contract or bdd or security" --cov --cov-branch \
		--cov-report=xml:reports/coverage.xml --junitxml=reports/junit.xml

sonar: reports
	docker run --rm --network host \
		-e SONAR_HOST_URL="$(SONAR_HOST_URL)" -e SONAR_TOKEN="$(SONAR_TOKEN)" \
		-v "$(CURDIR):/usr/src" sonarsource/sonar-scanner-cli

# Contrat OpenAPI versionné dans le dépôt ; un test échoue s'il diffère de l'API.
openapi:
	uv run python -m intendant.bootstrap.export_openapi > docs/api/openapi.json

# Démonstration locale (voir compose.yaml)
up:
	docker compose up -d --build --wait

up-langfuse:
	docker compose --profile langfuse up -d --build --wait

down:
	docker compose --profile langfuse down

# Client TypeScript généré depuis le contrat OpenAPI (story S8)
api-client: openapi
	cd frontend && npm run generate:api

# Interface Angular (Node : frontend/.nvmrc). Le client généré doit être à jour du contrat.
check-front: api-client
	git diff --exit-code -- docs/api/openapi.json frontend/src/app/api
	cd frontend && npx ng lint
	cd frontend && npx ng test --watch=false --coverage --coverage-reporters=lcov --coverage-reporters=text-summary
	cd frontend && npx ng build
	cd frontend && npm audit --audit-level=high

# Ordre : du plus rapide au plus lent, arrêt au premier échec.
check: lint type arch cov audit check-front
	@echo "Tous les contrôles bloquants sont passés."
