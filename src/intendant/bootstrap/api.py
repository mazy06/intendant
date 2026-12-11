"""Racine de composition de l'API HTTP (FastAPI).

Variables d'environnement :
- `INTENDANT_PACK_DIR` : pack servi (par défaut `packs/exemple-groupe`) ;
- `INTENDANT_OIDC_ISSUER`, `INTENDANT_OIDC_JWKS_URL`, `INTENDANT_OIDC_AUDIENCE` (`intendant-api` par
  défaut), `INTENDANT_OIDC_USER_CLAIM` (`email` par défaut) : vérification des jetons d'accès.
  Sans émetteur, les routes `/v1` répondent 503 ;
- `INTENDANT_DATABASE_URL`, `INTENDANT_REDIS_URL`, `INTENDANT_LANGFUSE_URL` : dépendances sondées
  par `/health` quand elles sont déclarées.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from fastapi import FastAPI
from opentelemetry.trace import TracerProvider

from intendant.bootstrap.ingestion import build_document_validation, document_store
from intendant.bootstrap.services import AUDIT_LOG, build_pack_services, build_workflow_services
from intendant.documents.application.ingestion import DOCUMENT_WORKFLOW
from intendant.documents.entrypoints.http import build_documents_router
from intendant.documents.entrypoints.validation import build_validation_router
from intendant.organisation.entrypoints.http import build_configuration_router
from intendant.organisation.infrastructure.health import PackHealthProbe
from intendant.organisation.public import ReadEffectiveConfiguration
from intendant.socle.audit.infrastructure.jsonl_log import JsonlAuditLog
from intendant.socle.identite.entrypoints.http import bearer_identity
from intendant.socle.identite.entrypoints.profile import (
    build_profile_name_router,
    build_profile_router,
)
from intendant.socle.identite.infrastructure.jwt_verifier import JwtTokenVerifier
from intendant.socle.identite.infrastructure.profile_files import ProfileFiles
from intendant.socle.identite.public import TokenVerifier
from intendant.socle.orchestration.public import RunInspection
from intendant.socle.sante.entrypoints.http import build_health_router
from intendant.socle.sante.infrastructure.probes import HttpProbe, PostgresProbe, RedisProbe
from intendant.socle.sante.public import CheckReadiness, HealthProbe

# Version du contrat : la majeure est le préfixe des routes (`/v1`), le client Angular est
# généré depuis `docs/api/openapi.json` (`make openapi`).
API_VERSION = "1.1.0"
DEFAULT_PACK = Path("packs") / "exemple-groupe"
LANGFUSE_HEALTH = "/api/public/health"
DEFAULT_AUDIENCE = "intendant-api"


class InvalidApiConfigurationError(ValueError):
    """Variable d'environnement de l'API absente ou incohérente : refus au démarrage."""


def create_app(
    environ: Mapping[str, str] | None = None, tracer_provider: TracerProvider | None = None
) -> FastAPI:
    env = os.environ if environ is None else environ
    pack_dir = Path(env.get("INTENDANT_PACK_DIR", "").strip() or DEFAULT_PACK)
    pack = build_pack_services(pack_dir, env, tracer_provider)
    probes: list[HealthProbe] = [PackHealthProbe(pack.resolve), *_dependency_probes(env)]

    def reader_for(actor: str) -> ReadEffectiveConfiguration:
        return build_pack_services(
            pack_dir, {**env, "INTENDANT_ACTOR": actor}, tracer_provider
        ).read

    def readable_units(user_name: str) -> set[str]:
        return {unit.value for unit in pack.read.readable_units(user_name)}

    def inspect_document_runs(units: set[str], offset: int, limit: int) -> list[RunInspection]:
        workflows = build_workflow_services(pack_dir, env, tracer_provider)
        try:
            return workflows.inspect_runs(DOCUMENT_WORKFLOW, units, offset, limit)
        finally:
            workflows.close()

    def inspect_document_run(run_id: str, units: set[str]) -> RunInspection | None:
        workflows = build_workflow_services(pack_dir, env, tracer_provider)
        try:
            return workflows.inspect_run(DOCUMENT_WORKFLOW, run_id, units)
        finally:
            workflows.close()

    app = FastAPI(
        title="Intendant",
        version=API_VERSION,
        summary="Plateforme d'agents IA multi-BU : santé et configuration effective des UO.",
    )
    app.include_router(build_health_router(CheckReadiness(probes)))
    identity = bearer_identity(_verifier(env))
    avatars = ProfileFiles(pack_dir / ".intendant" / "avatars", "jpg")
    names = ProfileFiles(pack_dir / ".intendant" / "profile-names", "json")
    app.include_router(build_configuration_router(reader_for, identity))
    app.include_router(
        build_documents_router(
            identity,
            readable_units,
            inspect_document_runs,
            JsonlAuditLog(pack_dir / AUDIT_LOG).records,
            inspect_run=inspect_document_run,
            read_file=document_store(pack_dir, env).get,
        )
    )
    app.include_router(
        build_validation_router(
            identity,
            lambda: build_workflow_services(pack_dir, env, tracer_provider),
            readable_units,
            build_document_validation(pack_dir, env),
        )
    )
    app.include_router(build_profile_router(identity, avatars.read, avatars.write))
    app.include_router(build_profile_name_router(identity, names.read, names.write))
    return app


def _verifier(env: Mapping[str, str]) -> TokenVerifier | None:
    issuer = env.get("INTENDANT_OIDC_ISSUER", "").strip()
    if not issuer:
        return None
    jwks_url = env.get("INTENDANT_OIDC_JWKS_URL", "").strip()
    if not jwks_url.startswith(("https://", "http://")):
        raise InvalidApiConfigurationError("INTENDANT_OIDC_JWKS_URL : adresse http(s) attendue")
    return JwtTokenVerifier(
        issuer,
        env.get("INTENDANT_OIDC_AUDIENCE", "").strip() or DEFAULT_AUDIENCE,
        jwks_url,
        env.get("INTENDANT_OIDC_USER_CLAIM", "").strip() or "email",
    )


def _dependency_probes(env: Mapping[str, str]) -> list[HealthProbe]:
    probes: list[HealthProbe] = []
    if url := env.get("INTENDANT_DATABASE_URL", "").strip():
        probes.append(PostgresProbe(url))
    if url := env.get("INTENDANT_REDIS_URL", "").strip():
        probes.append(RedisProbe.from_url(url))
    if url := env.get("INTENDANT_LANGFUSE_URL", "").strip():
        probes.append(HttpProbe("langfuse", url.rstrip("/") + LANGFUSE_HEALTH))
    return probes
