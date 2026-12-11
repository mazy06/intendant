"""Faux adaptateurs de l'ingestion des documents (contexte documents)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime

from intendant.documents.application.ingestion import IngestionConfig, IngestionJob
from intendant.documents.domain.ingestion import IncomingFile, SourceConfig


class InMemorySource:
    """Source en mémoire : fichiers en attente et classement de chacun."""

    def __init__(self, *files: IncomingFile, broken: bool = False) -> None:
        self.pending = list(files)
        self.settled: dict[str, str] = {}
        self.closed = False
        self._broken = broken

    def read(self) -> Iterable[IncomingFile]:
        if self._broken:
            raise OSError("source injoignable")
        return list(self.pending)

    def settle(self, file: IncomingFile, outcome: str) -> None:
        self.settled[file.reference] = outcome
        if outcome != "attente":
            self.pending = [f for f in self.pending if f.reference != file.reference]

    def close(self) -> None:
        self.closed = True


class FakeReaders:
    def __init__(self, sources: Mapping[str, InMemorySource]) -> None:
        self.sources = sources

    def open(self, org_unit: str, source: SourceConfig, max_bytes: int) -> InMemorySource:  # noqa: ARG002 (port)
        return self.sources[source.name]


class FixedConfig:
    def __init__(self, config: IngestionConfig) -> None:
        self.config = config

    def for_unit(self, org_unit: str) -> IngestionConfig:  # noqa: ARG002 (port)
        return self.config


class FixedPages:
    def __init__(self, pages: int | None = 1) -> None:
        self.pages_ = pages

    def pages(self, content: bytes) -> int | None:  # noqa: ARG002 (port)
        return self.pages_


class InMemoryStore:
    def __init__(self, *, broken: bool = False) -> None:
        self.objects: dict[str, bytes] = {}
        self._broken = broken

    def put(self, key: str, content: bytes, mime: str) -> None:  # noqa: ARG002 (port)
        if self._broken:
            raise OSError("stockage indisponible")
        self.objects[key] = content

    def get(self, key: str) -> bytes:
        if self._broken:
            raise OSError("stockage indisponible")
        return self.objects[key]


class InMemoryLedger:
    def __init__(self) -> None:
        self.seen: set[tuple[str, str]] = set()
        self.counts: dict[tuple[str, ...], int] = {}

    def claim(self, org_unit: str, fingerprint: str) -> bool:
        if (org_unit, fingerprint) in self.seen:
            return False
        self.seen.add((org_unit, fingerprint))
        return True

    def release(self, org_unit: str, fingerprint: str) -> None:
        self.seen.discard((org_unit, fingerprint))

    def reserve(
        self, org_unit: str, source: str, slot: str, source_quota: int, unit_quota: int
    ) -> bool:
        by_source, by_unit = (org_unit, source, slot), (org_unit, slot)
        if (
            self.counts.get(by_source, 0) >= source_quota
            or self.counts.get(by_unit, 0) >= unit_quota
        ):
            return False
        self.counts[by_source] = self.counts.get(by_source, 0) + 1
        self.counts[by_unit] = self.counts.get(by_unit, 0) + 1
        return True


@dataclass
class ListQueue:
    jobs: list[IngestionJob] = field(default_factory=list)
    broken: bool = False

    def enqueue(self, job: IngestionJob) -> None:
        if self.broken:
            raise OSError("file indisponible")
        self.jobs.append(job)


@dataclass
class RecordingAudit:
    events: list[tuple[str, str, str, str]] = field(default_factory=list)

    def record(self, action: str, org_unit: str, *, outcome: str, resource: str = "") -> None:
        self.events.append((action, org_unit, outcome, resource))


@dataclass
class RecordingAlerts:
    alerts: list[tuple[str, str]] = field(default_factory=list)

    def quota_reached(self, org_unit: str, source: str) -> None:
        self.alerts.append((org_unit, source))


@dataclass
class FixedClock:
    instant: datetime = datetime(2026, 12, 11, 9, 30, tzinfo=UTC)

    def now(self) -> datetime:
        return self.instant
