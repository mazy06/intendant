"""Cas d'usage : relève des sources d'une UO, et traitement d'un document admis (worker)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

from intendant.documents.application.ports import (
    Clock,
    DocumentRunStarter,
    DocumentStore,
    IngestionAudit,
    IngestionConfigSource,
    IngestionLedger,
    IngestionQueue,
    PageCounter,
    QuotaAlerts,
    Settlement,
    SourceReader,
    SourceReaders,
)
from intendant.documents.domain.ingestion import (
    IncomingFile,
    IngestionConfig,
    IngestionJob,
    Mime,
    SourceConfig,
    SourceKind,
    detect_mime,
    fingerprint,
    hour_slot,
    screen,
    storage_key,
)

GOVERNANCE_WAIT_PREFIX = "attente_gouvernance_"

__all__ = [
    "DOCUMENT_WORKFLOW",
    "OPTIONAL_INPUTS",
    "RECORD_STEP",
    "WAIT_STEP",
    "WORKFLOW_INPUTS",
    "IngestSources",
    "IngestionConfig",
    "IngestionJob",
    "IngestionReport",
    "ProcessIngestionJob",
]

ACTION = "documents.ingestion"
# Sort du fichier dans sa source selon l'issue : un doublon a déjà été pris en charge.
_SETTLEMENTS: dict[str, Settlement] = {
    "admis": "traite",
    "doublon": "traite",
    "refuse": "refuse",
    "ignore": "ignore",
    "attente": "attente",
    "erreur": "attente",
}
STARTED = "documents.traitement.demarre"
# Traitement démarré pour chaque document admis : enregistrement, puis attente de l'extraction.
DOCUMENT_WORKFLOW = "document_recu"
RECORD_STEP, WAIT_STEP = "enregistrement", "attente_extraction"
WORKFLOW_INPUTS = ("cle", "empreinte", "source", "type_mime")
OPTIONAL_INPUTS = ("expediteur",)


@dataclass
class IngestionReport:
    """Bilan d'une relève : nombre de fichiers par source et par issue, erreurs par source
    (nom de l'exception seulement : un message pourrait contenir une adresse ou un chemin)."""

    by_source: dict[str, Counter[str]] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)

    def count(self, source: str, outcome: str) -> None:
        self.by_source.setdefault(source, Counter())[outcome] += 1

    def counts(self, source: str) -> dict[str, int]:
        return dict(self.by_source.get(source, Counter()))


@dataclass(frozen=True, slots=True)
class IngestSources:
    config: IngestionConfigSource
    readers: SourceReaders
    pages: PageCounter
    store: DocumentStore
    ledger: IngestionLedger
    queue: IngestionQueue
    audit: IngestionAudit
    alerts: QuotaAlerts
    clock: Clock
    paused: Callable[[str], bool] | None = None
    enabled: Callable[[str], bool] | None = None

    def receive_file(self, org_unit: str, file: IncomingFile) -> IngestionReport:
        """Admet une pièce choisie dans le navigateur, via le même circuit que la relève."""
        report = IngestionReport()
        if self.enabled is not None and not self.enabled(org_unit):
            report.errors["secteur"] = "module_factures_inactif"
            return report
        if self.paused is not None and self.paused(org_unit):
            report.errors["gouvernance"] = "arret_gouvernance"
            return report
        config = self.config.for_unit(org_unit)
        source = SourceConfig(file.source, SourceKind.FOLDER, {})
        outcome, _ = self._take(org_unit, config, source, file)
        report.count(source.name, outcome)
        if outcome == "attente":
            self.alerts.quota_reached(org_unit, source.name)
        return report

    def execute(self, org_unit: str, *, only_source: str | None = None) -> IngestionReport:
        """Relève chaque source de l'UO une fois. Une source injoignable n'arrête pas les
        autres. Complexité : O(F) pour F fichiers relevés, plus la lecture des PDF."""
        report = IngestionReport()
        if self.enabled is not None and not self.enabled(org_unit):
            report.errors["secteur"] = "module_factures_inactif"
            return report
        if self.paused is not None and self.paused(org_unit):
            report.errors["gouvernance"] = "arret_gouvernance"
            return report
        config = self.config.for_unit(org_unit)
        for source in config.sources:
            if only_source is not None and source.name != only_source:
                continue
            try:
                reader = self.readers.open(org_unit, source, config.limits.max_bytes)
                try:
                    self._drain(org_unit, config, source, reader, report)
                finally:
                    reader.close()
            except OSError as error:
                report.errors[source.name] = type(error).__name__
                self.audit.record(
                    f"{ACTION}.erreur", org_unit, outcome="source_injoignable", resource=source.name
                )
        return report

    def _drain(
        self,
        org_unit: str,
        config: IngestionConfig,
        source: SourceConfig,
        reader: SourceReader,
        report: IngestionReport,
    ) -> None:
        alerted = False
        for file in reader.read():
            if self.paused is not None and self.paused(org_unit):
                report.errors["gouvernance"] = "arret_gouvernance"
                return
            outcome, settlement = self._take(org_unit, config, source, file)
            reader.settle(file, settlement)
            report.count(source.name, outcome)
            if outcome == "attente" and not alerted:
                self.alerts.quota_reached(org_unit, source.name)
                alerted = True

    def _take(
        self, org_unit: str, config: IngestionConfig, source: SourceConfig, file: IncomingFile
    ) -> tuple[str, Settlement]:
        digest = fingerprint(file.content)
        pages = self.pages.pages(file.content) if detect_mime(file.content) is Mime.PDF else None
        screening = screen(file, config.limits, pages)
        if screening.verdict == "admis":
            outcome, code = self._admit(
                org_unit=org_unit,
                config=config,
                source=source,
                file=file,
                digest=digest,
                mime=str(screening.mime),
            )
        else:
            outcome, code = screening.verdict, screening.code
        self._audit(outcome, org_unit, code, f"{source.name}/{digest}")
        return outcome, _SETTLEMENTS[outcome]

    def _admit(  # noqa: PLR0913 (étapes d'un document déjà contrôlé : tout son contexte)
        self,
        *,
        org_unit: str,
        config: IngestionConfig,
        source: SourceConfig,
        file: IncomingFile,
        digest: str,
        mime: str,
    ) -> tuple[str, str]:
        """Doublon, quota, puis stockage et mise en file. Rend l'issue et son code d'audit."""
        if not self.ledger.claim(org_unit, digest):
            return "doublon", "doublon"
        slot = hour_slot(self.clock.now())
        quotas = (source.quota_per_hour, config.limits.quota_per_hour)
        if not self.ledger.reserve(org_unit, source.name, slot, *quotas):
            self.ledger.release(org_unit, digest)
            return "attente", "quota_atteint"
        key = storage_key(org_unit, digest)
        job = IngestionJob(org_unit, source.name, digest, key, mime, file.sender)
        try:
            self.store.put(job.key, file.content, job.mime)
            self.queue.enqueue(job)
        except OSError:
            # Rien n'est perdu : le fichier reste dans sa source, son empreinte est libérée.
            self.ledger.release(org_unit, digest)
            return "erreur", "stockage_ou_file"
        return "admis", "admis"

    def _audit(self, outcome: str, org_unit: str, code: str, resource: str) -> None:
        self.audit.record(f"{ACTION}.{outcome}", org_unit, outcome=code, resource=resource)


@dataclass(frozen=True, slots=True)
class ProcessIngestionJob:
    """Worker : démarre le traitement `document_recu` d'un document admis."""

    starter: DocumentRunStarter
    audit: IngestionAudit

    def execute(self, job: IngestionJob) -> str:
        inputs = {
            "cle": job.key,
            "empreinte": job.fingerprint,
            "source": job.source,
            "type_mime": str(job.mime),
        }
        if job.sender:
            inputs["expediteur"] = job.sender
        run_id = self.starter.start(job.org_unit, inputs)
        self.audit.record(
            STARTED, job.org_unit, outcome="demarre", resource=f"{job.source}/{job.fingerprint}"
        )
        return run_id
