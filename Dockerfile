# Image de Morphic : construction avec uv, exécution sans uv ni outils de build, utilisateur non root.
# Aujourd'hui l'image porte la CLI (`morphic pack ...`) ; l'API FastAPI arrive avec la story S7.

FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.8 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Dépendances d'abord : cette couche reste en cache tant que uv.lock ne change pas.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.12-slim AS runtime
RUN useradd --create-home --uid 10001 morphic
COPY --from=build --chown=morphic:morphic /app/.venv /app/.venv
COPY --chown=morphic:morphic packs /app/packs
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
WORKDIR /app
USER morphic
ENTRYPOINT ["morphic"]
CMD ["--help"]
