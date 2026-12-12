from collections.abc import Mapping
from dataclasses import dataclass

from intendant.connaissances.domain.catalog import Changes, Entry, Finding


class InputError(ValueError):
    """Le dossier ou l'annuaire ne permet pas de produire un état fiable."""


class CatalogError(RuntimeError):
    """Impossible de publier l'état du catalogue."""


@dataclass(frozen=True)
class Inspection:
    documents: int = 0
    findings: tuple[Finding, ...] = ()
    error: str | None = None

    @property
    def status(self) -> str:
        if self.error:
            return "source_invalide"
        return "anomalies" if self.findings else "conforme"


@dataclass(frozen=True)
class Plan:
    inspection: Inspection
    entries: Mapping[str, Entry]
    status: str


@dataclass(frozen=True)
class SyncResult:
    inspection: Inspection
    changes: Changes
    status: str
