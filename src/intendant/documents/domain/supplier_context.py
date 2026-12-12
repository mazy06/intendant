"""Regroupement de valeurs approuvées, avec leurs pièces d'origine."""

import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime
from hashlib import sha256


@dataclass(frozen=True, slots=True)
class SupplierSource:
    piece_id: str
    reference: str
    uo: str
    connecteur: str = "documents"


@dataclass(frozen=True, slots=True)
class SupplierObservation:
    nom: str
    tva: str
    source: SupplierSource


@dataclass(frozen=True, slots=True)
class SupplierDecision:
    version: str
    piece_retenue: str
    nom_retenu: str
    motif: str
    acteur: str
    decide_le: datetime
    sources: tuple[SupplierObservation, ...]


@dataclass(frozen=True, slots=True)
class SupplierNameReview:
    source_piece_id: str
    version: str
    decision: SupplierDecision | None = None


@dataclass(frozen=True, slots=True)
class SupplierReviewDetail:
    version: str
    modifiable: bool
    sources: tuple[SupplierObservation, ...]
    decision: SupplierDecision | None


@dataclass(frozen=True, slots=True)
class SupplierContext:
    tva: str
    observations: tuple[SupplierObservation, ...]
    a_verifier: bool
    lu_le: datetime
    page_suivante: bool
    revues: tuple[SupplierNameReview, ...] = ()


def supplier_review_version(first: SupplierObservation, second: SupplierObservation) -> str | None:
    if first.tva != second.tva or _label(first.nom) == _label(second.nom):
        return None
    evidence = sorted((first, second), key=lambda row: row.source.piece_id)
    encoded = json.dumps([asdict(item) for item in evidence], sort_keys=True).encode()
    return sha256(encoded).hexdigest()


def _label(name: str) -> str:
    return " ".join(name.casefold().split())


def supplier_context(
    anchor: SupplierObservation,
    candidates: tuple[SupplierObservation, ...],
    read_at: datetime,
    *,
    next_page: bool = False,
    decisions: Mapping[str, SupplierDecision] | None = None,
) -> SupplierContext:
    observations = (anchor, *(value for value in candidates if value.tva == anchor.tva))
    saved = decisions or {}
    reviews = tuple(
        SupplierNameReview(value.source.piece_id, version, saved.get(version))
        for value in observations[1:]
        if (version := supplier_review_version(anchor, value)) is not None
    )
    return SupplierContext(
        anchor.tva,
        observations,
        any(review.decision is None for review in reviews),
        read_at,
        next_page,
        reviews,
    )
