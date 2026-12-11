"""Cas d'usage de l'audit avec un journal en mémoire."""

from __future__ import annotations

import dataclasses

import pytest

from intendant.socle.audit.public import (
    AuditLogError,
    AuditRecorder,
    InvalidAuditEntryError,
    VerifyAuditLog,
)
from tests.fakes.audit import InMemoryAuditLog, TickingClock

pytestmark = pytest.mark.unit


def _recorder(log: InMemoryAuditLog) -> AuditRecorder:
    return AuditRecorder(log, TickingClock(), actor="local:conformite", product="socle")


def test_recorder_stamps_actor_product_and_time() -> None:
    log = InMemoryAuditLog()

    _recorder(log).record("directory.import", "", outcome="accepte", details={"uo": 6, "a": 1})

    (event,) = log.events
    assert (event.actor, event.product, event.action, event.org_unit, event.outcome) == (
        "local:conformite",
        "socle",
        "directory.import",
        "",
        "accepte",
    )
    assert event.details == (("a", 1), ("uo", 6))
    assert event.timestamp.isoformat() == "2026-12-10T09:00:00+00:00"


def test_recorder_refuses_free_text() -> None:
    with pytest.raises(InvalidAuditEntryError):
        _recorder(InMemoryAuditLog()).record("directory.import", "", outcome="refusé : alice")


def test_recorder_failure_propagates() -> None:
    """Pas d'interrupteur : un journal indisponible fait échouer l'action auditée."""
    with pytest.raises(AuditLogError):
        _recorder(InMemoryAuditLog(broken=True)).record("directory.import", "", outcome="accepte")


def test_verify_reports_an_intact_log_and_a_tampered_one() -> None:
    log = InMemoryAuditLog()
    recorder = _recorder(log)
    for _ in range(3):
        recorder.record("directory.import", "", outcome="accepte")
    head = log.events[-1].hash

    assert VerifyAuditLog(log).execute(anchor=head).intact

    log.events[0] = dataclasses.replace(log.events[0], outcome="refuse")
    assert not VerifyAuditLog(log).execute(anchor=head).intact
