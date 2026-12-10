"""Racine de composition de l'API HTTP (FastAPI).

Variables d'environnement :
- `MORPHIC_PACK_DIR` : pack servi (par défaut `packs/exemple-groupe`) ;
- `MORPHIC_OIDC_ISSUER`, `MORPHIC_OIDC_JWKS_URL`, `MORPHIC_OIDC_AUDIENCE` (`morphic-api` par
  défaut), `MORPHIC_OIDC_USER_CLAIM` (`email` par défaut) : vérification des jetons d'accès.
  Sans émetteur, les routes `/v1` répondent 503 ;
- `MORPHIC_DATABASE_URL`, `MORPHIC_REDIS_URL`, `MORPHIC_LANGFUSE_URL` : dépendances sondées
  par `/health` quand elles sont déclarées.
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
from morphic.organisation.public import ReadEffectiveConfiguration
from morphic.socle.identite.entrypoints.http import bearer_identity
from morphic.socle.identite.infrastructure.jwt_verifier import JwtTokenVerifier
from morphic.socle.identite.public import TokenVerifier
from morphic.socle.sante.entrypoints.http import build_health_router
from morphic.socle.sante.infrastructure.probes import HttpProbe, PostgresProbe, RedisProbe
from morphic.socle.sante.public import CheckReadiness, HealthProbe

# Version du contrat : la majeure est le préfixe des routes (`/v1`), le client Angular est
# généré depuis `docs/api/openapi.json` (`make openapi`).
API_VERSION = "1.1.0"
DEFAULT_PACK = Path("packs") / "exemple-groupe"
LANGFUSE_HEALTH = "/api/public/health"
DEFAULT_AUDIENCE = "morphic-api"


class InvalidApiConfigurationError(ValueError):
    """Variable d'environnement de l'API absente ou incohérente : refus au démarrage."""


def create_app(
    environ: Mapping[str, str] | None = None, tracer_provider: TracerProvider | None = None
) -> FastAPI:
    env = os.environ if environ is None else environ
    pack_dir = Path(env.get("MORPHIC_PACK_DIR", "").strip() or DEFAULT_PACK)
    resolve = build_pack_services(pack_dir, env, tracer_provider).resolve
    probes: list[HealthProbe] = [PackHealthProbe(resolve), *_dependency_probes(env)]

    def reader_for(actor: str) -> ReadEffectiveConfiguration:
        return build_pack_services(pack_dir, {**env, "MORPHIC_ACTOR": actor}, tracer_provider).read

    app = FastAPI(
        title="Morphic",
        version=API_VERSION,
        summary="Plateforme d'agents IA multi-BU : santé et configuration effective des UO.",
    )
    app.include_router(build_health_router(CheckReadiness(probes)))
    app.include_router(build_configuration_router(reader_for, bearer_identity(_verifier(env))))
    return app


def _verifier(env: Mapping[str, str]) -> TokenVerifier | None:
    issuer = env.get("MORPHIC_OIDC_ISSUER", "").strip()
    if not issuer:
        return None
    jwks_url = env.get("MORPHIC_OIDC_JWKS_URL", "").strip()
    if not jwks_url.startswith(("https://", "http://")):
        raise InvalidApiConfigurationError("MORPHIC_OIDC_JWKS_URL : adresse http(s) attendue")
    return JwtTokenVerifier(
        issuer,
        env.get("MORPHIC_OIDC_AUDIENCE", "").strip() or DEFAULT_AUDIENCE,
        jwks_url,
        env.get("MORPHIC_OIDC_USER_CLAIM", "").strip() or "email",
    )


def _dependency_probes(env: Mapping[str, str]) -> list[HealthProbe]:
    probes: list[HealthProbe] = []
    if url := env.get("MORPHIC_DATABASE_URL", "").strip():
        probes.append(PostgresProbe(url))
    if url := env.get("MORPHIC_REDIS_URL", "").strip():
        probes.append(RedisProbe.from_url(url))
    if url := env.get("MORPHIC_LANGFUSE_URL", "").strip():
        probes.append(HttpProbe("langfuse", url.rstrip("/") + LANGFUSE_HEALTH))
    return probes
