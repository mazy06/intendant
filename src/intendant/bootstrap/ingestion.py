"""Composition de l'ingestion des documents (produit A, S14).

Redis si `INTENDANT_REDIS_URL` est défini (registre partagé et file Arq traitée par
`intendant documents worker`), sinon SQLite dans le pack et traitement aussitôt relevé.
S3 si `INTENDANT_S3_ENDPOINT` est défini (`INTENDANT_S3_ACCESS_KEY`, `INTENDANT_S3_SECRET_KEY`,
`INTENDANT_S3_BUCKET`), sinon disque dans le pack.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from intendant.bootstrap.services import (
    AUDIT_LOG,
    audit_actor,
    build_document_catalog,
    build_pack_services,
    build_workflow_services,
)
from intendant.documents.application.ports import (
    DocumentStore,
    IngestionAudit,
    IngestionLedger,
    IngestionQueue,
)
from intendant.documents.application.validation import DocumentValidation
from intendant.documents.infrastructure.duplicate_index import (
    PostgresDuplicateIndex,
    SqliteDuplicateIndex,
)
from intendant.documents.infrastructure.einvoice import XmlElectronicInvoiceReader
from intendant.documents.infrastructure.extraction_llm import GatewayExtractionModel
from intendant.documents.infrastructure.extraction_ocr import TesseractOcr
from intendant.documents.infrastructure.extraction_visual import PositionedVisualReader
from intendant.documents.infrastructure.intake_selection import IntakeSelection
from intendant.documents.infrastructure.ledger import SqliteIngestionLedger
from intendant.documents.infrastructure.pack_ingestion import PackIngestionConfig
from intendant.documents.infrastructure.pages import PdfiumPageCounter, PdfiumText
from intendant.documents.infrastructure.sources import PackSourceReaders
from intendant.documents.infrastructure.storage import FileSystemDocumentStore
from intendant.documents.infrastructure.supplier_directory import PackSupplierDirectory
from intendant.documents.infrastructure.supplier_memory import PackSupplierMemory
from intendant.documents.public import (
    CheckDocuments,
    ExtractDocument,
    IngestSources,
    ProcessIngestionJob,
    ReadElectronicInvoice,
)
from intendant.gouvernance.infrastructure.switches import Switches
from intendant.organisation.domain.sectors import effective_sector
from intendant.organisation.infrastructure.sectors import SECTOR_DATABASE, SqliteSectorSettings
from intendant.socle.audit.infrastructure.jsonl_log import JsonlAuditLog
from intendant.socle.audit.infrastructure.jsonl_log import SystemClock as AuditClock
from intendant.socle.audit.public import AuditRecorder

DOCUMENTS_PRODUCT = "documents"
LOCAL_LEDGER = Path(".intendant") / "ingestion.sqlite"
LOCAL_STORE = Path(".intendant") / "documents"
DEFAULT_BUCKET = "intendant-documents"


@dataclass
class IngestionServices:
    ingest: IngestSources
    process: ProcessIngestionJob
    redis_url: str  # vide : pas de file, chaque document est traité aussitôt relevé
    _closers: list[Callable[[], None]] = field(default_factory=list)

    def run_worker(self, *, burst: bool) -> int:
        """Traite la file ; rend le nombre de documents traités."""
        from intendant.documents.infrastructure.runtime import arq_worker  # noqa: PLC0415

        worker = arq_worker(self.redis_url, self.process, burst=burst)
        worker.run()
        return int(worker.jobs_complete)

    def close(self) -> None:
        for close in reversed(self._closers):
            close()


def build_ingestion_services(
    pack_dir: Path, environ: Mapping[str, str] | None = None
) -> IngestionServices:
    # Imports différés : Arq, MinIO et LangGraph ne servent qu'à ces commandes.
    from intendant.documents.infrastructure.runtime import (  # noqa: PLC0415
        InlineIngestionQueue,
        LoggingQuotaAlerts,
        OrchestrationRunStarter,
        SystemClock,
    )

    env = os.environ if environ is None else environ
    workflows = build_workflow_services(pack_dir, env)
    audit = documents_audit(pack_dir, env)
    process = ProcessIngestionJob(OrchestrationRunStarter(workflows.start), audit)
    closers: list[Callable[[], None]] = [workflows.close]
    redis_url = env.get("INTENDANT_REDIS_URL", "").strip()
    ledger: IngestionLedger
    queue: IngestionQueue
    if redis_url:
        ledger, queue = _redis(redis_url, closers)
    else:
        sqlite_ledger = SqliteIngestionLedger(pack_dir / LOCAL_LEDGER)
        closers.append(sqlite_ledger.close)
        ledger, queue = sqlite_ledger, InlineIngestionQueue(process)
    switches = Switches(pack_dir)
    sectors = SqliteSectorSettings(pack_dir / SECTOR_DATABASE)
    ingest = IngestSources(
        PackIngestionConfig(
            build_pack_services(pack_dir, env).runtime, intake_selection(pack_dir, env)
        ),
        PackSourceReaders(pack_dir),
        PdfiumPageCounter(),
        document_store(pack_dir, env),
        ledger,
        queue,
        audit,
        LoggingQuotaAlerts(),
        SystemClock(),
        paused=lambda unit: switches.paused(unit, "releve"),
        enabled=lambda unit: "factures" in effective_sector(unit, sectors.read()).modules,
    )
    return IngestionServices(ingest, process, redis_url, closers)


def intake_selection(pack_dir: Path, env: Mapping[str, str]) -> IntakeSelection:
    return IntakeSelection(
        pack_dir / ".intendant" / "source-selection.sqlite",
        env.get("INTENDANT_DOCUMENT_SOURCE_PROFILES", ""),
        pack_dir,
    )


def _redis(url: str, closers: list[Callable[[], None]]) -> tuple[IngestionLedger, IngestionQueue]:
    import redis  # noqa: PLC0415

    from intendant.documents.infrastructure.ledger import RedisIngestionLedger  # noqa: PLC0415
    from intendant.documents.infrastructure.runtime import ArqIngestionQueue  # noqa: PLC0415

    client = redis.Redis.from_url(url)
    closers.append(client.close)
    queue = ArqIngestionQueue(url)
    closers.append(queue.close)
    return RedisIngestionLedger(client), queue


def documents_audit(pack_dir: Path, env: Mapping[str, str]) -> IngestionAudit:
    from intendant.documents.infrastructure.runtime import SocleIngestionAudit  # noqa: PLC0415

    return SocleIngestionAudit(
        AuditRecorder(
            JsonlAuditLog(pack_dir / AUDIT_LOG), AuditClock(), audit_actor(env), DOCUMENTS_PRODUCT
        )
    )


def build_einvoice_reading(pack_dir: Path, env: Mapping[str, str]) -> ReadElectronicInvoice:
    """Étape `lecture_electronique` du traitement `document_recu` (S15)."""
    return ReadElectronicInvoice(
        document_store(pack_dir, env),
        XmlElectronicInvoiceReader(),
        PdfiumText(),
        documents_audit(pack_dir, env),
    )


def build_document_extraction(pack_dir: Path, env: Mapping[str, str]) -> ExtractDocument:
    """Étape S16, sans création d'un client LLM avant le premier appel."""
    from intendant.bootstrap import services  # noqa: PLC0415 (composition circulaire)

    return ExtractDocument(
        document_store(pack_dir, env),
        PositionedVisualReader(TesseractOcr()),
        build_document_catalog(pack_dir, env),
        GatewayExtractionModel(lambda: services.build_llm_gateway(pack_dir, env)),
        documents_audit(pack_dir, env),
        PackSupplierMemory(pack_dir / "memoire-fournisseurs"),
    )


def build_document_controls(pack_dir: Path, env: Mapping[str, str]) -> CheckDocuments:
    db_url = env.get("INTENDANT_DATABASE_URL", "").strip()
    duplicates = (
        PostgresDuplicateIndex(db_url)
        if db_url
        else SqliteDuplicateIndex(pack_dir / ".intendant" / "doublons.sqlite")
    )
    return CheckDocuments(
        build_document_catalog(pack_dir, env),
        duplicates,
        PackSupplierDirectory(pack_dir / "referentiel-fournisseurs"),
        AuditClock(),
        documents_audit(pack_dir, env),
    )


def build_document_validation(pack_dir: Path, env: Mapping[str, str]) -> DocumentValidation:
    log = JsonlAuditLog(pack_dir / AUDIT_LOG)

    def audit(actor: str, org_unit: str, reference: str, outcome: str, version: int) -> None:
        AuditRecorder(log, AuditClock(), actor, DOCUMENTS_PRODUCT).record(
            "documents.validation",
            org_unit,
            outcome=outcome,
            resource=reference,
            details={"version": version},
        )

    return DocumentValidation(build_document_catalog(pack_dir, env), audit)


def document_store(pack_dir: Path, env: Mapping[str, str]) -> DocumentStore:
    endpoint = env.get("INTENDANT_S3_ENDPOINT", "").strip()
    if not endpoint:
        return FileSystemDocumentStore(pack_dir / LOCAL_STORE)
    from minio import Minio  # noqa: PLC0415
    from urllib3 import PoolManager, Timeout  # noqa: PLC0415

    from intendant.documents.infrastructure.storage import S3DocumentStore  # noqa: PLC0415

    client = Minio(
        endpoint.split("://", 1)[-1],
        access_key=env.get("INTENDANT_S3_ACCESS_KEY"),
        secret_key=env.get("INTENDANT_S3_SECRET_KEY"),
        secure=endpoint.startswith("https://"),
        http_client=PoolManager(timeout=Timeout(connect=3, read=15)),
    )
    return S3DocumentStore(client, env.get("INTENDANT_S3_BUCKET", DEFAULT_BUCKET))
