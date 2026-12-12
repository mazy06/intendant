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
from collections.abc import Iterator, Mapping
from contextlib import ExitStack, contextmanager
from datetime import datetime
from functools import partial
from pathlib import Path

from fastapi import FastAPI
from opentelemetry.trace import TracerProvider

from intendant.bootstrap.draft_grants import PackDraftPolicy, draft_clients, draft_store
from intendant.bootstrap.ingestion import (
    build_document_validation,
    build_ingestion_services,
    document_store,
    intake_selection,
)
from intendant.bootstrap.knowledge import build_web_assistant
from intendant.bootstrap.mcp import documents_mcp_audit, mount_documents_mcp
from intendant.bootstrap.services import (
    AUDIT_LOG,
    build_llm_spending,
    build_pack_services,
    build_supplier_index,
    build_workflow_services,
)
from intendant.connaissances.entrypoints.http import build_knowledge_router
from intendant.connaissances.infrastructure.feedback import SqliteFeedback
from intendant.documents.application.ingestion import DOCUMENT_WORKFLOW, IngestionReport
from intendant.documents.application.intake import INTAKE_SOURCE, LOCAL_IMPORT_SOURCE
from intendant.documents.domain.ingestion import IncomingFile
from intendant.documents.entrypoints.draft_request_service import DraftRequests
from intendant.documents.entrypoints.draft_requests import build_draft_requests_router
from intendant.documents.entrypoints.http import InvoiceReads, build_documents_router
from intendant.documents.entrypoints.intake import build_intake_router
from intendant.documents.entrypoints.supplier_review import (
    SupplierReviewAccess,
    build_supplier_review_router,
)
from intendant.documents.entrypoints.validation import build_validation_router
from intendant.documents.infrastructure.draft_links import DraftLinks
from intendant.gouvernance.entrypoints.http import ROLE, SwitchChange, build_governance_router
from intendant.gouvernance.infrastructure.switches import Switches
from intendant.organisation.application.sectors import SectorAccess
from intendant.organisation.entrypoints.http import build_configuration_router
from intendant.organisation.entrypoints.sectors import build_sectors_router
from intendant.organisation.infrastructure.health import PackHealthProbe
from intendant.organisation.infrastructure.sectors import (
    SECTOR_DATABASE,
    SqliteSectorRegisters,
    SqliteSectorSettings,
)
from intendant.organisation.public import ReadEffectiveConfiguration
from intendant.socle.audit.infrastructure.jsonl_log import JsonlAuditLog, SystemClock
from intendant.socle.audit.public import AuditRecorder
from intendant.socle.identite.application.demo_expiry import ExpiringDemoVerifier
from intendant.socle.identite.entrypoints.http import bearer_identity
from intendant.socle.identite.entrypoints.profile import (
    build_profile_name_router,
    build_profile_router,
)
from intendant.socle.identite.infrastructure.jwt_verifier import JwtTokenVerifier
from intendant.socle.identite.infrastructure.profile_files import ProfileFiles
from intendant.socle.identite.public import Identity, TokenVerifier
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


def create_app(  # noqa: PLR0915 (composition des routes et de leurs dépendances)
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

    sector_settings = SqliteSectorSettings(pack_dir / SECTOR_DATABASE)

    sector_access = SectorAccess(pack.read.directory, sector_settings)

    invoice_units = partial(sector_access.for_module, module="factures")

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

    @contextmanager
    def lock_supplier_runs(run_ids: tuple[str, ...]) -> Iterator[None]:
        workflows = build_workflow_services(pack_dir, env, tracer_provider)
        with ExitStack() as stack:
            stack.callback(workflows.close)
            for run_id in run_ids:
                stack.enter_context(workflows.lock(run_id))
            yield

    app = FastAPI(
        title="Intendant",
        version=API_VERSION,
        summary="Plateforme d'agents IA multi-BU : santé et configuration effective des UO.",
    )
    app.include_router(build_health_router(CheckReadiness(probes)))
    identity = bearer_identity(_verifier(env))
    app.include_router(
        build_sectors_router(
            identity,
            sector_access.units,
            sector_settings,
            ROLE,
            registers=SqliteSectorRegisters(sector_settings),
        )
    )
    feedback = SqliteFeedback(pack_dir / ".intendant/connaissances-retours.sqlite")
    app.include_router(
        build_knowledge_router(
            identity,
            lambda user: build_web_assistant(pack_dir, {**env, "INTENDANT_ACTOR": user.actor}),
            feedback.save,
            feedback.rate,
            available_units=lambda user: sector_access.for_module(user, "connaissances"),
        )
    )
    avatars = ProfileFiles(pack_dir / ".intendant" / "avatars", "jpg")
    names = ProfileFiles(pack_dir / ".intendant" / "profile-names", "json")
    app.include_router(build_configuration_router(reader_for, identity))
    switches = Switches(pack_dir)
    journal = JsonlAuditLog(pack_dir / AUDIT_LOG)

    def audit_switch(user: Identity, change: SwitchChange) -> None:
        AuditRecorder(journal, SystemClock(), user.actor, "documents").record(
            "gouvernance.arret.modification",
            change.uo,
            outcome="suspendu" if change.suspendu else "reactive",
            resource=change.outil,
        )

    app.include_router(
        build_governance_router(
            identity,
            readable_units,
            build_llm_spending(pack_dir),
            journal.records,
            switches=switches,
            audit=audit_switch,
        )
    )
    document_validation = build_document_validation(pack_dir, env)
    requests = DraftRequests(
        lambda: build_workflow_services(pack_dir, env, tracer_provider),
        invoice_units,
        document_validation,
        PackDraftPolicy(pack.resolve),
        draft_store(pack_dir),
        draft_clients(env),
        documents_mcp_audit(pack_dir, tracer_provider),
        switches.paused,
    )
    supplier_index = build_supplier_index(pack_dir, env)
    app.include_router(
        build_documents_router(
            identity,
            invoice_units,
            inspect_document_runs,
            journal.records,
            inspect_run=inspect_document_run,
            read_file=document_store(pack_dir, env).get,
            draft_link=DraftLinks(pack.resolve),
            validation=document_validation,
            draft_status=requests.visible_status,
            supplier_lookup=supplier_index.search,
            supplier_decisions=supplier_index.decisions,
        )
    )
    app.include_router(
        build_supplier_review_router(
            identity,
            SupplierReviewAccess(
                inspect_document_run,
                invoice_units,
                document_validation,
                supplier_index,
                lock_supplier_runs,
                lambda unit: switches.paused(unit, "validation"),
            ),
        )
    )
    app.include_router(
        build_validation_router(
            identity,
            lambda: build_workflow_services(pack_dir, env, tracer_provider),
            invoice_units,
            document_validation,
            paused=lambda unit: switches.paused(unit, "validation"),
        )
    )

    def sync_intake(unit: str) -> IngestionReport:
        ingestion = build_ingestion_services(pack_dir, env)
        try:
            return ingestion.ingest.execute(unit, only_source=INTAKE_SOURCE)
        finally:
            ingestion.close()

    def receive_local(unit: str, name: str, content: bytes) -> IngestionReport:
        ingestion = build_ingestion_services(pack_dir, env)
        try:
            return ingestion.ingest.receive_file(
                unit, IncomingFile(LOCAL_IMPORT_SOURCE, name, name, content)
            )
        finally:
            ingestion.close()

    app.include_router(
        build_intake_router(
            identity,
            invoice_units,
            intake_selection(pack_dir, env),
            sync_intake,
            receive_local,
            admin_role=ROLE,
        )
    )
    app.include_router(build_profile_router(identity, avatars.read, avatars.write))
    app.include_router(build_profile_name_router(identity, names.read, names.write))
    app.include_router(build_draft_requests_router(identity, requests))
    mount_documents_mcp(
        app,
        env,
        pack_dir,
        InvoiceReads(
            invoice_units,
            inspect_document_runs,
            inspect_document_run,
            document_validation,
            switches.paused,
        ),
        requests,
    )
    return app


def _verifier(env: Mapping[str, str]) -> TokenVerifier | None:
    issuer = env.get("INTENDANT_OIDC_ISSUER", "").strip()
    if not issuer:
        return None
    jwks_url = env.get("INTENDANT_OIDC_JWKS_URL", "").strip()
    if not jwks_url.startswith(("https://", "http://")):
        raise InvalidApiConfigurationError("INTENDANT_OIDC_JWKS_URL : adresse http(s) attendue")
    verifier = JwtTokenVerifier(
        issuer,
        env.get("INTENDANT_OIDC_AUDIENCE", "").strip() or DEFAULT_AUDIENCE,
        jwks_url,
        env.get("INTENDANT_OIDC_USER_CLAIM", "").strip() or "email",
    )
    expiry = env.get("INTENDANT_DEMO_EXPIRES_AT", "").strip()
    if not expiry:
        return verifier
    message = "INTENDANT_DEMO_EXPIRES_AT : échéance ISO 8601 avec fuseau attendue"
    try:
        deadline = datetime.fromisoformat(expiry)
    except ValueError:
        raise InvalidApiConfigurationError(message) from None
    if deadline.utcoffset() is None:
        raise InvalidApiConfigurationError(message)
    return ExpiringDemoVerifier(verifier, deadline)


def _dependency_probes(env: Mapping[str, str]) -> list[HealthProbe]:
    probes: list[HealthProbe] = []
    if url := env.get("INTENDANT_DATABASE_URL", "").strip():
        probes.append(PostgresProbe(url))
    if url := env.get("INTENDANT_REDIS_URL", "").strip():
        probes.append(RedisProbe.from_url(url))
    if url := env.get("INTENDANT_LANGFUSE_URL", "").strip():
        probes.append(HttpProbe("langfuse", url.rstrip("/") + LANGFUSE_HEALTH))
    return probes
