# Makefile — commandes qualité de la plateforme.
.PHONY: install fmt lint type arch test test-all cov reports sonar audit bench check check-front api-client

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

audit:
	uv run pip-audit

bench:
	uv run pytest -m slow tests/performance --benchmark-only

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

# Client TypeScript généré depuis l'OpenAPI de FastAPI (adapter le générateur choisi)
api-client:
	uv run python -m morphic.bootstrap.export_openapi > frontend/openapi.json
	cd frontend && npm run generate:api

check-front: api-client
	git diff --exit-code -- frontend/src/app/api
	cd frontend && npx ng lint && npx tsc --noEmit -p tsconfig.json
	cd frontend && npx ng test --watch=false
	cd frontend && npm audit --audit-level=high

# Ordre : du plus rapide au plus lent, arrêt au premier échec.
# check-front rejoindra check avec le squelette Angular (story S8).
check: lint type arch cov audit
	@echo "Tous les contrôles bloquants sont passés."
