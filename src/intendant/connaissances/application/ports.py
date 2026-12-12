from collections.abc import Callable
from typing import Protocol

from intendant.connaissances.application.results import Plan, SyncResult
from intendant.connaissances.domain.catalog import Directory, Document


class DocumentSource(Protocol):
    def read(self) -> tuple[Document, ...]: ...


class DirectorySource(Protocol):
    def read(self) -> Directory: ...


class Catalog(Protocol):
    def reconcile(self, prepare: Callable[[], Plan]) -> SyncResult:
        """Prépare et publie sous le même verrou une vue complète de la source."""
        ...
