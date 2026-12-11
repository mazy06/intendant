"""Cas d'usage : relève des sources d'une UO (faux adaptateurs)."""

from __future__ import annotations

import dataclasses

import pytest

from intendant.documents.application.ingestion import (
    IngestionConfig,
    IngestSources,
    ProcessIngestionJob,
)
from intendant.documents.domain.ingestion import (
    MIN_USEFUL_BYTES,
    IncomingFile,
    IngestionLimits,
    SourceConfig,
    SourceKind,
    fingerprint,
)
from tests.fakes.ingestion import (
    FakeReaders,
    FixedClock,
    FixedConfig,
    FixedPages,
    InMemoryLedger,
    InMemorySource,
    InMemoryStore,
    ListQueue,
    RecordingAlerts,
    RecordingAudit,
)

pytestmark = pytest.mark.unit

UO = "exemple-france/bu-services"
LIMITS = IngestionLimits(max_bytes=1_000_000, max_pages=50, quota_per_hour=3)


def _pdf(n: int) -> bytes:
    return b"%PDF-1.7\n" + str(n).encode() + b"x" * MIN_USEFUL_BYTES


def _file(source: str, n: int, content: bytes | None = None) -> IncomingFile:
    return IncomingFile(source, f"f{n}.pdf", f"f{n}.pdf", _pdf(n) if content is None else content)


class World:
    def __init__(self, *, source_quota: int = 10, **sources: InMemorySource) -> None:
        configs = tuple(
            SourceConfig(name, SourceKind.FOLDER, {"path": name}, source_quota)
            for name in sorted(sources)
        )
        self.sources = sources
        self.ledger = InMemoryLedger()
        self.store = InMemoryStore()
        self.queue = ListQueue()
        self.audit = RecordingAudit()
        self.alerts = RecordingAlerts()
        self.clock = FixedClock()
        self.ingest = IngestSources(
            FixedConfig(IngestionConfig(LIMITS, configs)),
            FakeReaders(sources),
            FixedPages(2),
            self.store,
            self.ledger,
            self.queue,
            self.audit,
            self.alerts,
            self.clock,
        )

    def outcomes(self) -> list[tuple[str, str]]:
        return [(action, outcome) for action, _, outcome, _ in self.audit.events]


def test_an_admitted_document_is_stored_queued_and_settled() -> None:
    world = World(depot=InMemorySource(_file("depot", 1)))

    report = world.ingest.execute(UO)

    [job] = world.queue.jobs
    digest = fingerprint(_pdf(1))
    assert job.org_unit == UO
    assert job.source == "depot"
    assert job.fingerprint == digest
    assert world.store.objects[job.key] == _pdf(1)
    assert job.key == f"{UO}/{digest}"
    assert job.mime == "application/pdf"
    assert world.sources["depot"].settled == {"f1.pdf": "traite"}
    assert world.sources["depot"].closed
    assert report.counts("depot") == {"admis": 1}
    assert world.audit.events == [("documents.ingestion.admis", UO, "admis", f"depot/{digest}")]


def test_the_same_content_is_processed_once_even_from_another_source() -> None:
    world = World(boite=InMemorySource(_file("boite", 1)), depot=InMemorySource(_file("depot", 1)))

    report = world.ingest.execute(UO)

    assert len(world.queue.jobs) == 1
    assert report.counts("boite") == {"admis": 1}
    assert report.counts("depot") == {"doublon": 1}
    assert world.sources["depot"].settled == {"f1.pdf": "traite"}


def test_a_duplicate_is_still_a_duplicate_on_the_next_run() -> None:
    world = World(depot=InMemorySource(_file("depot", 1)))
    world.ingest.execute(UO)
    world.sources["depot"].pending.append(_file("depot", 1))

    assert world.ingest.execute(UO).counts("depot") == {"doublon": 1}


def test_a_refused_file_is_audited_with_its_reason_and_set_apart() -> None:
    world = World(depot=InMemorySource(_file("depot", 1, b"MZ" + b"x" * MIN_USEFUL_BYTES)))

    report = world.ingest.execute(UO)

    assert world.queue.jobs == []
    assert report.counts("depot") == {"refuse": 1}
    assert world.sources["depot"].settled == {"f1.pdf": "refuse"}
    assert world.outcomes() == [("documents.ingestion.refuse", "type_non_admis")]


def test_beyond_the_hourly_quota_files_wait_in_their_source_and_an_alert_is_raised() -> None:
    world = World(depot=InMemorySource(*(_file("depot", n) for n in range(5))))

    report = world.ingest.execute(UO)

    assert report.counts("depot") == {"admis": 3, "attente": 2}
    assert len(world.queue.jobs) == 3
    assert [f.reference for f in world.sources["depot"].pending] == ["f3.pdf", "f4.pdf"]
    assert world.alerts.alerts == [(UO, "depot")]
    assert ("documents.ingestion.attente", "quota_atteint") in world.outcomes()


def test_a_waiting_file_is_taken_the_next_hour_without_being_lost() -> None:
    world = World(depot=InMemorySource(*(_file("depot", n) for n in range(5))))
    world.ingest.execute(UO)
    world.clock.instant = world.clock.instant.replace(hour=10)

    assert world.ingest.execute(UO).counts("depot") == {"admis": 2}
    assert world.sources["depot"].pending == []


def test_the_source_quota_applies_before_the_unit_quota() -> None:
    world = World(source_quota=1, depot=InMemorySource(_file("depot", 1), _file("depot", 2)))

    assert world.ingest.execute(UO).counts("depot") == {"admis": 1, "attente": 1}


def test_an_unreachable_source_does_not_stop_the_others() -> None:
    world = World(boite=InMemorySource(broken=True), depot=InMemorySource(_file("depot", 1)))

    report = world.ingest.execute(UO)

    assert report.errors == {"boite": "OSError"}
    assert report.counts("depot") == {"admis": 1}


def test_a_storage_failure_leaves_the_file_in_its_source_and_frees_its_fingerprint() -> None:
    world = World(depot=InMemorySource(_file("depot", 1)))
    world.ingest = dataclasses.replace(world.ingest, store=InMemoryStore(broken=True))

    report = world.ingest.execute(UO)

    assert report.counts("depot") == {"erreur": 1}
    assert world.sources["depot"].settled == {"f1.pdf": "attente"}
    assert world.ledger.seen == set()


def test_the_worker_starts_one_run_per_job() -> None:
    world = World(depot=InMemorySource(_file("depot", 1)))
    world.ingest.execute(UO)
    started: list[tuple[str, dict[str, str]]] = []

    class Starter:
        def start(self, org_unit: str, inputs: dict[str, str]) -> str:
            started.append((org_unit, inputs))
            return "document_recu-1"

    run_id = ProcessIngestionJob(Starter(), world.audit).execute(world.queue.jobs[0])

    assert run_id == "document_recu-1"
    [(org_unit, inputs)] = started
    assert org_unit == UO
    assert inputs == {
        "cle": world.queue.jobs[0].key,
        "empreinte": world.queue.jobs[0].fingerprint,
        "source": "depot",
        "type_mime": "application/pdf",
    }
    assert world.outcomes()[-1] == ("documents.traitement.demarre", "demarre")


def test_the_sender_of_an_email_is_passed_to_the_run_never_to_the_audit() -> None:
    file = IncomingFile("boite", "7/1", "f.pdf", _pdf(1), sender="fournisseur@exemple.test")
    world = World(boite=InMemorySource(file))
    world.ingest.execute(UO)
    started: list[dict[str, str]] = []

    class Starter:
        def start(self, org_unit: str, inputs: dict[str, str]) -> str:  # noqa: ARG002
            started.append(inputs)
            return "r"

    ProcessIngestionJob(Starter(), world.audit).execute(world.queue.jobs[0])

    assert started[0]["expediteur"] == "fournisseur@exemple.test"
    assert "fournisseur" not in repr(world.audit.events) + repr(world.queue.jobs)
