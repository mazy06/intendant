"""Ports du journal d'audit."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from typing import Protocol

from intendant.socle.audit.domain.journal import AuditEntry, AuditEvent, CorruptRecord


class AuditLog(Protocol):
    """Journal en ajout seul. Aucune méthode ne modifie ni ne supprime un événement."""

    def append(self, entry: AuditEntry, at: datetime) -> AuditEvent:
        """Chaîne `entry` au dernier événement et l'écrit durablement, d'un bloc.

        Atomique vis-à-vis des écritures concurrentes : deux processus n'obtiennent jamais le
        même numéro. Lève `AuditLogError` si le journal est illisible ou non inscriptible.
        """
        ...

    def records(self) -> Iterator[AuditEvent | CorruptRecord]:
        """Événements dans l'ordre d'écriture ; une ligne illisible devient `CorruptRecord`."""
        ...


class Clock(Protocol):
    def now(self) -> datetime:
        """Instant courant, en UTC."""
        ...
