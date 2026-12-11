"""Commandes `documents ingest` / `documents worker` et adaptateurs d'exécution, sans IO."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import pytest
from typer.testing import CliRunner

from intendant.documents.application.errors import DocumentsError
from intendant.documents.application.ingestion import IngestionReport, ProcessIngestionJob
from intendant.documents.domain.ingestion import IngestionJob
from intendant.documents.entrypoints.cli import build_documents_cli
from intendant.documents.infrastructure.pack_ingestion import PackIngestionConfig
from intendant.documents.infrastructure.runtime import (
    InlineIngestionQueue,
    LoggingQuotaAlerts,
    OrchestrationRunStarter,
    SocleIngestionAudit,
)
from intendant.organisation.public import MissingSecretsError, OrgUnitPath
from intendant.socle.audit.public import AuditLogError
from intendant.socle.orchestration.public import InvalidRunRequestError, RunRequest
from tests.fakes.ingestion import RecordingAudit

pytestmark = pytest.mark.unit

runner = CliRunner()
JOB = IngestionJob("fr", "depot", "abc", "fr/abc", "application/pdf")


@dataclass
class FakeIngest:
    report: IngestionReport = field(default_factory=IngestionReport)
    error: Exception | None = None

    def execute(self, org_unit: str) -> IngestionReport:  # noqa: ARG002
        if self.error:
            raise self.error
        return self.report


@dataclass
class FakeRuntime:
    ingest: Any
    redis_url: str = ""
    done: int = 0
    closed: bool = False

    def run_worker(self, *, burst: bool) -> int:
        assert burst
        return self.done

    def close(self) -> None:
        self.closed = True


def _cli(runtime: FakeRuntime) -> Any:
    return build_documents_cli(lambda _: None, lambda _: runtime)  # type: ignore[arg-type,return-value]


def test_ingest_prints_counts_per_source() -> None:
    report = IngestionReport()
    report.count("depot", "admis")
    report.count("depot", "admis")
    report.count("depot", "doublon")
    runtime = FakeRuntime(FakeIngest(report))

    result = runner.invoke(_cli(runtime), ["ingest", "pack", "--ou", "fr"])

    assert result.exit_code == 0
    assert "depot : 2 admis, 1 doublon" in result.output
    assert runtime.closed


def test_ingest_exits_1_when_a_source_is_unreachable() -> None:
    report = IngestionReport()
    report.errors["boite"] = "ConnectionError"

    result = runner.invoke(_cli(FakeRuntime(FakeIngest(report))), ["ingest", "pack", "--ou", "fr"])

    assert result.exit_code == 1
    assert "boite : injoignable (ConnectionError)" in result.output


def test_ingest_says_when_no_source_is_declared() -> None:
    result = runner.invoke(_cli(FakeRuntime(FakeIngest())), ["ingest", "pack", "--ou", "fr"])

    assert "Aucune source déclarée" in result.output


def test_ingest_exits_2_when_the_configuration_is_unusable() -> None:
    runtime = FakeRuntime(FakeIngest(error=DocumentsError("UO inconnue : xx")))

    result = runner.invoke(_cli(runtime), ["ingest", "pack", "--ou", "xx"])

    assert result.exit_code == 2
    assert "UO inconnue" in result.output
    assert runtime.closed


def test_worker_needs_a_queue() -> None:
    result = runner.invoke(_cli(FakeRuntime(FakeIngest())), ["worker", "pack", "--burst"])

    assert result.exit_code == 2
    assert "INTENDANT_REDIS_URL" in result.output


def test_worker_reports_how_many_documents_it_processed() -> None:
    runtime = FakeRuntime(FakeIngest(), redis_url="redis://r", done=3)

    result = runner.invoke(_cli(runtime), ["worker", "pack", "--burst"])

    assert result.exit_code == 0
    assert "3 document(s) traité(s)" in result.output


# Adaptateurs d'exécution


class _FailingStarter:
    def start(self, org_unit: str, inputs: dict[str, str]) -> str:  # noqa: ARG002
        raise DocumentsError("traitement non démarré")


def test_inline_queue_turns_a_failed_start_into_an_unavailable_queue() -> None:
    queue = InlineIngestionQueue(ProcessIngestionJob(_FailingStarter(), RecordingAudit()))

    with pytest.raises(OSError, match="non démarré"):
        queue.enqueue(JOB)


def test_run_starter_names_the_refused_request() -> None:
    class Start:
        def execute(self, request: RunRequest, *, dedupe_key: str | None = None) -> Any:  # noqa: ARG002
            raise InvalidRunRequestError("entrées manquantes : cle")

    with pytest.raises(DocumentsError, match="entrées manquantes"):
        OrchestrationRunStarter(Start()).start("fr", {})  # type: ignore[arg-type]


def test_audit_failure_fails_the_ingestion() -> None:
    class Recorder:
        def record(self, *args: object, **kwargs: object) -> None:  # noqa: ARG002
            raise AuditLogError("disque plein")

    with pytest.raises(DocumentsError, match="journal d'audit indisponible"):
        SocleIngestionAudit(Recorder()).record("a.b", "fr", outcome="admis")  # type: ignore[arg-type]


def test_quota_alert_is_logged_without_document_detail(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        LoggingQuotaAlerts().quota_reached("fr", "depot")

    assert "quota horaire atteint : UO fr, source depot" in caplog.text


# Configuration lue dans le pack


@dataclass
class _Runtime:
    error: Exception | None = None
    values: dict[str, object] = field(default_factory=dict)
    scopes: list[str] = field(default_factory=list)
    origins: dict[str, str] = field(default_factory=dict)

    def execute(self, org_unit: OrgUnitPath, scope: str = "") -> Any:  # noqa: ARG002
        self.scopes.append(scope)
        if self.error:
            raise self.error
        values = self.values

        class Configuration:
            pass

        configuration = Configuration()
        configuration.values = values  # type: ignore[attr-defined]
        configuration.origins = {  # type: ignore[attr-defined]
            **dict.fromkeys(values, "pack.yaml"),
            **self.origins,
        }

        class Runtime:
            def value(self, path: str) -> object:
                return values[path]

        runtime = Runtime()
        runtime.configuration = configuration  # type: ignore[attr-defined]
        return runtime


LIMITS = {
    "products.documents.ingestion.max_size_mb": 20,
    "products.documents.ingestion.max_pages": 50,
    "products.documents.ingestion.quota_per_hour": 200,
}


def test_pack_config_resolves_only_the_secrets_of_the_sources() -> None:
    runtime = _Runtime(
        values={
            **LIMITS,
            "products.documents.sources.depot.kind": "dossier",
            "products.documents.sources.depot.path": "depot",
        }
    )

    config = PackIngestionConfig(runtime).for_unit("exemple-france")  # type: ignore[arg-type]

    assert runtime.scopes == ["products.documents.sources"]
    assert [s.name for s in config.sources] == ["depot"]
    assert config.limits.max_pages == 50


def test_pack_config_refuses_a_mailbox_declared_by_a_unit() -> None:
    host = "products.documents.sources.b.host"
    runtime = _Runtime(
        values={**LIMITS, "products.documents.sources.b.kind": "imap", host: "pirate.test"},
        origins={host: "overlays/fr.yaml"},
    )

    with pytest.raises(DocumentsError, match=r"source interdite, b\.host"):
        PackIngestionConfig(runtime).for_unit("fr")  # type: ignore[arg-type]


def test_pack_config_names_a_badly_declared_source() -> None:
    runtime = _Runtime(values={**LIMITS, "products.documents.sources.x.kind": "ftp"})

    with pytest.raises(DocumentsError, match="source mal déclarée, x : type de source inconnu"):
        PackIngestionConfig(runtime).for_unit("fr")  # type: ignore[arg-type]


def test_pack_config_reports_missing_secrets_as_unusable() -> None:
    runtime = _Runtime(error=MissingSecretsError(["env://IMAP_PASSWORD"]))

    with pytest.raises(DocumentsError, match="IMAP_PASSWORD"):
        PackIngestionConfig(runtime).for_unit("fr")  # type: ignore[arg-type]


def test_pack_config_refuses_an_invalid_unit_path() -> None:
    with pytest.raises(DocumentsError):
        PackIngestionConfig(_Runtime()).for_unit("../etc")  # type: ignore[arg-type]
