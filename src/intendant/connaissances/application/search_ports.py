from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
from typing import Protocol

from intendant.connaissances.domain.catalog import Entry
from intendant.connaissances.domain.search import Grant, Hit, IndexedPassage, Snapshot


class AdmittedCatalog(Protocol):
    def snapshot(self) -> AbstractContextManager[Snapshot]: ...


class LiveAdmission(Protocol):
    def current_entries(self) -> Mapping[str, Entry]: ...


class Embedder(Protocol):
    def passages(self, texts: Sequence[str]) -> Sequence[tuple[float, ...]]: ...

    def query(self, text: str) -> tuple[float, ...]: ...


class VectorIndex(Protocol):
    def replace(self, namespace: str, rows: Sequence[IndexedPassage]) -> None: ...

    def search(
        self,
        namespace: str,
        grants: Sequence[Grant],
        vector: tuple[float, ...],
        limit: int,
    ) -> tuple[Hit, ...]:
        """Le moteur ne classe et ne renvoie que les versions expressément accordées."""
        ...
