# Image d'Intendant : construction avec uv, exécution sans uv ni outils de build, utilisateur non root.
# Par défaut l'image lance l'API (`intendant serve`) ; toute autre commande de la CLI reste possible
# (`docker run <image> pack validate packs/exemple-groupe`).

FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.8 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
ARG INTENDANT_KNOWLEDGE_EXTRA=""
WORKDIR /app
# Dépendances d'abord : cette couche reste en cache tant que uv.lock ne change pas.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-build --no-install-project ${INTENDANT_KNOWLEDGE_EXTRA:+--extra connaissances}
COPY README.md ./
COPY src ./src
RUN uv build --wheel --out-dir /tmp/intendant-wheel \
    && uv pip install --no-build --no-deps /tmp/intendant-wheel/*.whl

FROM python:3.12-slim AS runtime
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-fra tesseract-ocr-deu \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 intendant
COPY --from=build --chown=intendant:intendant /app/.venv /app/.venv
COPY --chown=intendant:intendant packs /app/packs
# État local du pack de démonstration (journal d'audit, traitements) : volume dans compose.
RUN install -d -o intendant -g intendant -m 0700 /app/packs/exemple-groupe/.intendant
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
WORKDIR /app
USER intendant
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=2)"]
ENTRYPOINT ["intendant"]
CMD ["serve", "--host", "0.0.0.0"]
