"""Faux adaptateurs du journal d'audit et des traces."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from intendant.socle.audit.domain.journal import next_event
from intendant.socle.audit.public import AuditEntry, AuditEvent, AuditLogError, CorruptRecord


class InMemoryAuditLog:
    def __init__(self, *, broken: bool = False) -> None:
        self.events: list[AuditEvent] = []
        self._broken = broken

    def append(self, entry: AuditEntry, at: datetime) -> AuditEvent:
        if self._broken:
            raise AuditLogError("journal d'audit non inscriptible")
        event = next_event(self.events[-1] if self.events else None, entry, at)
        self.events.append(event)
        return event

    def records(self) -> Iterator[AuditEvent | CorruptRecord]:
        yield from self.events


class TickingClock:
    """Une seconde de plus à chaque lecture, à partir du 10 décembre 2026 à 9 h UTC."""

    def __init__(self) -> None:
        self._next = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)

    def now(self) -> datetime:
        current, self._next = self._next, self._next + timedelta(seconds=1)
        return current


@dataclass(frozen=True, slots=True)
class Recorded:
    action: str
    org_unit: str
    outcome: str
    details: Mapping[str, int]


class RecordingAuditTrail:
    """Faux `AuditTrail` du contexte organisation : garde les appels, ou échoue sur demande."""

    def __init__(self, *, failure: Exception | None = None) -> None:
        self.calls: list[Recorded] = []
        self._failure = failure

    def record(
        self,
        action: str,
        org_unit: str,
        *,
        outcome: str,
        details: Mapping[str, int] | None = None,
    ) -> None:
        if self._failure is not None:
            raise self._failure
        self.calls.append(Recorded(action, org_unit, outcome, dict(details or {})))


@dataclass
class RecordingTracer:
    """Faux `Tracer` : garde le nom, l'UO et l'issue de chaque traitement."""

    spans: list[tuple[str, str, str]] = field(default_factory=list)

    @contextmanager
    def span(self, name: str, org_unit: str) -> Iterator[None]:
        try:
            yield
        except BaseException:
            self.spans.append((name, org_unit, "erreur"))
            raise
        self.spans.append((name, org_unit, "ok"))
