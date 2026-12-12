"""Admission et filtrage avant la recherche de proximité."""

import math
from collections.abc import Mapping
from dataclasses import dataclass, replace

from intendant.connaissances.application.results import InputError
from intendant.connaissances.application.search_ports import (
    AdmittedCatalog,
    Embedder,
    LiveAdmission,
    VectorIndex,
)
from intendant.connaissances.domain.catalog import Document, Entry
from intendant.connaissances.domain.search import (
    DIMENSIONS,
    MAX_CHARS,
    MAX_RESULTS,
    Hit,
    IndexedPassage,
    grant,
    passages,
)
from intendant.organisation.public import AuditTrail, Tracer

BATCH_SIZE = 64
MAX_PASSAGES = 20_000


@dataclass(frozen=True)
class IndexResult:
    documents: int
    passages: int


@dataclass(frozen=True)
class KnowledgeSearch:
    catalog: AdmittedCatalog
    live: LiveAdmission
    embedder: Embedder
    vectors: VectorIndex
    journal: AuditTrail
    tracer: Tracer

    def index(self) -> IndexResult:
        with self.tracer.span("connaissances.indexation", ""), self.catalog.snapshot() as admitted:
            current = self.live.current_entries()
            docs = [entry.document for _, entry in _current(admitted.entries, current)]
            rows = self._encode(docs)
            self.journal.record(
                "connaissances.decision_indexation",
                "",
                outcome="autorisee",
                details={"documents": len(docs), "passages": len(rows)},
            )
            self.vectors.replace(admitted.namespace, rows)
            return IndexResult(len(docs), len(rows))

    def search(self, user: str, query: str, limit: int) -> tuple[Hit, ...]:
        query = query.strip()
        if not user.strip() or not 1 <= len(query) <= MAX_CHARS or not 1 <= limit <= MAX_RESULTS:
            raise InputError("lecteur, longueur de la question ou limite invalide")
        with self.tracer.span("connaissances.recherche", ""), self.catalog.snapshot() as admitted:
            live = self.live.current_entries()
            eligible = {
                previous.document.id: previous.document
                for previous, current in _current(admitted.entries, live)
                if user in previous.readers and user in current.readers
            }
            hits = (
                self.vectors.search(
                    admitted.namespace,
                    [grant(doc) for doc in eligible.values()],
                    _vector(self.embedder.query(query)),
                    limit,
                )
                if eligible
                else ()
            )
            self.journal.record(
                "connaissances.recherche",
                "",
                outcome="effectuee",
                details={"documents_autorises": len(eligible), "passages": len(hits)},
            )
            return tuple(_annotate(hit, eligible[hit.document]) for hit in hits)

    def _encode(self, docs: list[Document]) -> list[IndexedPassage]:
        sources = [(doc, grant(doc), part) for doc in docs for part in passages(doc.text)]
        if len(sources) > MAX_PASSAGES:
            raise InputError("trop de passages pour une indexation locale")
        rows: list[IndexedPassage] = []
        for offset in range(0, len(sources), BATCH_SIZE):
            batch = sources[offset : offset + BATCH_SIZE]
            vectors = self.embedder.passages([part.text for _, _, part in batch])
            if len(vectors) != len(batch):
                raise InputError("le modèle local a retourné un nombre inattendu de vecteurs")
            rows.extend(
                IndexedPassage(ref, doc.title, doc.path, doc.language, part, _vector(vector))
                for (doc, ref, part), vector in zip(batch, vectors, strict=True)
            )
        return rows


def _current(
    admitted: Mapping[str, Entry],
    live: Mapping[str, Entry],
) -> list[tuple[Entry, Entry]]:
    return [
        (previous, current)
        for key, previous in admitted.items()
        if (current := live.get(key)) is not None
        and grant(previous.document) == grant(current.document)
    ]


def _vector(vector: tuple[float, ...]) -> tuple[float, ...]:
    if len(vector) != DIMENSIONS or not all(math.isfinite(x) for x in vector) or not any(vector):
        raise InputError("vecteur invalide produit par le modèle local")
    return vector


def _annotate(hit: Hit, document: Document) -> Hit:
    metadata = dict(document.metadata)
    return replace(
        hit,
        unit=document.unit,
        authority=metadata.get("autorite"),
        valid_until=metadata.get("valide_jusqu_au"),
    )
