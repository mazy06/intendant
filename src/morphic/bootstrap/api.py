"""Racine de composition de l'API HTTP (FastAPI).

Variables d'environnement :
- `MORPHIC_PACK_DIR` : pack servi (par défaut `packs/exemple-groupe`) ;
- `MORPHIC_DATABASE_URL`, `MORPHIC_REDIS_URL`, `MORPHIC_LANGFUSE_URL` : dépendances sondées
  par `/health` quand elles sont déclarées.

Pas d'authentification avant S8 : l'API n'est publiée que sur l'hôte local (`docker compose`).
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from fastapi import FastAPI
from opentelemetry.trace import TracerProvider

from morphic.bootstrap.services import build_pack_services
from morphic.organisation.entrypoints.http import build_configuration_router
from morphic.organisation.infrastructure.health import PackHealthProbe
from morphic.socle.sante.entrypoints.http import build_health_router
from morphic.socle.sante.infrastructure.probes import HttpProbe, PostgresProbe, RedisProbe
from morphic.socle.sante.public import CheckReadiness, HealthProbe

# Version du contrat : la majeure est le préfixe des routes (`/v1`), le client Angular est
# généré depuis `docs/api/openapi.json` (`make openapi`).
API_VERSION = "1.0.0"
DEFAULT_PACK = Path("packs") / "exemple-groupe"
LANGFUSE_HEALTH = "/api/public/health"


def create_app(
    environ: Mapping[str, str] | None = None, tracer_provider: TracerProvider | None = None
) -> FastAPI:
    env = os.environ if environ is None else environ
    pack_dir = Path(env.get("MORPHIC_PACK_DIR", "").strip() or DEFAULT_PACK)
    resolve = build_pack_services(pack_dir, env, tracer_provider).resolve
    probes: list[HealthProbe] = [PackHealthProbe(resolve), *_dependency_probes(env)]
    app = FastAPI(
        title="Morphic",
        version=API_VERSION,
        summary="Plateforme d'agents IA multi-BU : santé et configuration effective des UO.",
    )
    app.include_router(build_health_router(CheckReadiness(probes)))
    app.include_router(build_configuration_router(resolve))
    return app


def _dependency_probes(env: Mapping[str, str]) -> list[HealthProbe]:
    probes: list[HealthProbe] = []
    if url := env.get("MORPHIC_DATABASE_URL", "").strip():
        probes.append(PostgresProbe(url))
    if url := env.get("MORPHIC_REDIS_URL", "").strip():
        probes.append(RedisProbe.from_url(url))
    if url := env.get("MORPHIC_LANGFUSE_URL", "").strip():
        probes.append(HttpProbe("langfuse", url.rstrip("/") + LANGFUSE_HEALTH))
    return probes
