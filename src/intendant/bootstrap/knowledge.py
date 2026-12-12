"""Câblage du connecteur de connaissances local."""

import os
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from intendant.bootstrap.services import (
    _PRODUCT_DATA,
    AUDIT_LOG,
    _tracer_provider,
    audit_actor,
    build_llm_gateway,
    build_scim_source,
)
from intendant.connaissances.application.answer import KnowledgeAnswer, KnowledgeAssistant
from intendant.connaissances.application.ports import DocumentSource
from intendant.connaissances.application.results import InputError
from intendant.connaissances.application.search import KnowledgeSearch
from intendant.connaissances.application.sync import SynchronizeFolder
from intendant.connaissances.infrastructure.directory import ScimPermissions
from intendant.connaissances.infrastructure.drive import DriveConfig, DriveSource, GoogleDriveHttp
from intendant.connaissances.infrastructure.drive_credentials import DriveCredentials
from intendant.connaissances.infrastructure.folder import FolderSource
from intendant.connaissances.infrastructure.local_embeddings import LocalEmbeddings
from intendant.connaissances.infrastructure.pgvector_index import PgvectorIndex
from intendant.connaissances.infrastructure.sqlite_catalog import SqliteCatalog
from intendant.connaissances.infrastructure.translation import GatewayTranslation
from intendant.organisation.infrastructure.audit import SocleAuditTrail
from intendant.organisation.infrastructure.yaml_pack import YamlPackSource
from intendant.socle.audit.infrastructure.jsonl_log import JsonlAuditLog, SystemClock
from intendant.socle.audit.public import AuditRecorder
from intendant.socle.observabilite.tracing import OtelTracer

PRODUCT = "connaissances"


def build_knowledge_services(
    pack: Path, folder: Path, scim: Path, env: Mapping[str, str] | None = None
) -> SynchronizeFolder:
    env = os.environ if env is None else env
    config = YamlPackSource(pack, _PRODUCT_DATA / "defaults.yaml")
    journal = AuditRecorder(
        JsonlAuditLog(pack / AUDIT_LOG), SystemClock(), audit_actor(env), PRODUCT
    )
    return SynchronizeFolder(
        _source(folder, env),
        ScimPermissions(build_scim_source(scim), config.directory_mappings),
        SqliteCatalog(pack / ".intendant/connaissances.sqlite"),
        SocleAuditTrail(journal),
        OtelTracer(_tracer_provider(env), product=PRODUCT),
    )


def build_knowledge_search(
    pack: Path, folder: Path, scim: Path, model: Path, env: Mapping[str, str] | None = None
) -> KnowledgeSearch:
    env = os.environ if env is None else env
    dsn = env.get("INTENDANT_DATABASE_URL", "").strip()
    if not dsn:
        raise InputError("renseignez INTENDANT_DATABASE_URL pour pgvector")
    sync = build_knowledge_services(pack, folder, scim, env)
    return KnowledgeSearch(
        SqliteCatalog(pack / ".intendant/connaissances.sqlite"),
        sync,
        LocalEmbeddings(model),
        PgvectorIndex(dsn),
        sync.journal,
        sync.tracer,
    )


def build_knowledge_assistant(
    pack: Path, folder: Path, scim: Path, model: Path, env: Mapping[str, str] | None = None
) -> KnowledgeAssistant:
    search = build_knowledge_search(pack, folder, scim, model, env)
    config = YamlPackSource(pack, _PRODUCT_DATA / "defaults.yaml")
    readers = ScimPermissions(build_scim_source(scim), config.directory_mappings)
    translator = GatewayTranslation(build_llm_gateway(pack, env))
    return KnowledgeAssistant(
        KnowledgeAnswer(search.search, translator, lambda: datetime.now(UTC).date()),
        readers.reader,
    )


def _source(folder: Path, env: Mapping[str, str]) -> DocumentSource:
    marker = folder / "drive.json"
    if not marker.is_file():
        return FolderSource(folder)
    config = DriveConfig.load(marker)
    credentials = DriveCredentials(
        env.get("INTENDANT_DRIVE_CREDENTIALS", ""), config.service_account
    )
    return DriveSource(config, GoogleDriveHttp(credentials.token))


def build_web_assistant(pack: Path, env: Mapping[str, str]) -> KnowledgeAssistant:
    keys = ("INTENDANT_KNOWLEDGE_FOLDER", "INTENDANT_KNOWLEDGE_SCIM", "INTENDANT_KNOWLEDGE_MODEL")
    paths = [env.get(key, "").strip() for key in keys]
    if not all(paths):
        raise InputError("assistant de connaissances indisponible")
    folder, scim, model = (Path(path) for path in paths)
    return build_knowledge_assistant(pack, folder, scim, model, env)
