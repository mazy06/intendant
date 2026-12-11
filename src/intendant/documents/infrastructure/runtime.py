"""Adaptateurs d'exécution de l'ingestion : file (locale ou Arq sur Redis), démarrage du
traitement `document_recu`, audit, alertes et horloge."""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from arq import create_pool
from arq.connections import RedisSettings
from arq.worker import Worker, func
from redis.exceptions import RedisError

from intendant.documents.application.errors import DocumentsError
from intendant.documents.application.ingestion import DOCUMENT_WORKFLOW, ProcessIngestionJob
from intendant.documents.domain.ingestion import IngestionJob
from intendant.socle.audit.public import AuditLogError, AuditRecorder, InvalidAuditEntryError
from intendant.socle.orchestration.public import OrchestrationError, RunRequest, StartWorkflow

JOB_FUNCTION = "traiter_document"
_JOB_FIELDS = ("org_unit", "source", "fingerprint", "key", "mime", "sender")
_LOG = logging.getLogger("intendant.documents.ingestion")


class InlineIngestionQueue:
    """Sans Redis : le document est traité aussitôt, dans le même processus."""

    def __init__(self, process: ProcessIngestionJob) -> None:
        self._process = process

    def enqueue(self, job: IngestionJob) -> None:
        try:
            self._process.execute(job)
        except DocumentsError as error:
            # Traitement non démarré : le document reste dans sa source, repris ensuite.
            raise OSError(str(error)) from error


class ArqIngestionQueue:
    """File Arq sur Redis. L'identifiant de la tâche est l'empreinte dans l'UO : une
    seconde mise en file du même document est sans effet."""

    def __init__(self, redis_url: str) -> None:
        self._runner = asyncio.Runner()
        settings = RedisSettings.from_dsn(redis_url)
        settings.conn_retries = 1  # la relève échoue vite et laisse les fichiers en place
        try:
            self._pool = self._runner.run(
                create_pool(settings, job_serializer=_serialize, job_deserializer=_deserialize)
            )
        except (RedisError, OSError) as error:
            self._runner.close()
            raise OSError(f"file Redis injoignable : {type(error).__name__}") from error

    def enqueue(self, job: IngestionJob) -> None:
        try:
            self._runner.run(
                self._pool.enqueue_job(
                    JOB_FUNCTION, asdict(job), _job_id=f"{job.org_unit}:{job.fingerprint}"
                )
            )
        except RedisError as error:
            raise OSError(f"file Redis : {type(error).__name__}") from error

    def close(self) -> None:
        self._runner.run(self._pool.aclose())
        self._runner.close()


def _serialize(document: dict[str, Any]) -> bytes:
    """JSON, pas pickle (défaut d'Arq) : un message déposé dans Redis par un tiers ne peut
    pas exécuter de code dans le worker."""
    return json.dumps(document).encode()


def _deserialize(raw: bytes) -> dict[str, Any]:
    document = json.loads(raw)
    if not isinstance(document, dict):
        raise TypeError("tâche Arq : objet JSON attendu")
    return document


async def _process(ctx: dict[str, Any], job: dict[str, str]) -> str:
    """Exécution synchrone : un document à la fois par worker (base des traitements
    partagée) ; on monte en charge en lançant plusieurs workers."""
    process: ProcessIngestionJob = ctx["process"]
    fields = {name: str(job[name]) for name in _JOB_FIELDS}  # KeyError : tâche malformée
    return process.execute(IngestionJob(**fields))


def arq_worker(redis_url: str, process: ProcessIngestionJob, *, burst: bool) -> Worker:
    """Worker Arq qui démarre un traitement par document ; `burst` : s'arrête file vide."""
    return Worker(
        functions=[func(_process, name=JOB_FUNCTION)],
        redis_settings=RedisSettings.from_dsn(redis_url),
        job_serializer=_serialize,
        job_deserializer=_deserialize,
        ctx={"process": process},
        burst=burst,
        handle_signals=not burst,
        max_jobs=1,
        max_tries=3,
    )


class OrchestrationRunStarter:
    def __init__(self, start: StartWorkflow) -> None:
        self._start = start

    def start(self, org_unit: str, inputs: dict[str, str]) -> str:
        try:
            return self._start.execute(
                RunRequest(DOCUMENT_WORKFLOW, org_unit, inputs), dedupe_key=inputs.get("empreinte")
            ).run_id
        except OrchestrationError as error:
            raise DocumentsError(f"traitement non démarré : {error}") from error


class SocleIngestionAudit:
    """L'audit n'a pas d'interrupteur : s'il échoue, la relève échoue avec lui."""

    def __init__(self, recorder: AuditRecorder) -> None:
        self._recorder = recorder

    def record(self, action: str, org_unit: str, *, outcome: str, resource: str = "") -> None:
        try:
            self._recorder.record(action, org_unit, outcome=outcome, resource=resource)
        except (AuditLogError, InvalidAuditEntryError) as error:
            raise DocumentsError(f"journal d'audit indisponible : {error}") from error


class LoggingQuotaAlerts:
    def quota_reached(self, org_unit: str, source: str) -> None:
        _LOG.warning(
            "quota horaire atteint : UO %s, source %s ; documents mis en attente", org_unit, source
        )


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)
