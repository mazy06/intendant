"""Vérification d'une proposition de découpage sur les pages du PDF original."""

from __future__ import annotations

from collections.abc import Mapping, Set
from dataclasses import dataclass
from hashlib import sha256
from typing import Any, TypeGuard

from intendant.documents.domain.extraction import Locate, corroborates

LOT_AMBIGU = "lot_ambigu"
_MIN_PIECES = 2
_MAX_PIECES = 8
_MAX_ANCHOR_LENGTH = 180


@dataclass(frozen=True, slots=True)
class PdfPages:
    first: int
    last: int

    def contains(self, page: int) -> bool:
        return self.first <= page <= self.last

    def data(self) -> dict[str, int]:
        return {"debut": self.first, "fin": self.last}

    def reference(self, org_unit: str, parent: str) -> str:
        return sha256(f"{org_unit}:{parent}:{self.first}:{self.last}".encode()).hexdigest()[:32]


@dataclass(frozen=True, slots=True)
class PdfPiece:
    pages: PdfPages
    kind: str
    number: str


@dataclass(frozen=True, slots=True)
class PdfLot:
    pieces: tuple[PdfPiece, ...]
    outside: tuple[PdfPages, ...]


def read_lot(
    payload: Mapping[str, Any], page_count: int, types: Set[str], locate: Locate
) -> PdfLot | None:
    """Chaque page a une place unique. Une pièce commence par un numéro vérifiable."""
    ranges = payload.get("plages")
    if (
        payload.get("piece_unique") is not False
        or payload.get("ambigu", False) is not False
        or not isinstance(ranges, list)
        or not 1 <= len(ranges) <= page_count
    ):
        return None
    pieces: list[PdfPiece] = []
    outside: list[PdfPages] = []
    numbers: set[str] = set()
    start = 1
    for candidate in ranges:
        pages = _range(candidate, start, page_count)
        if pages is None:
            return None
        start = pages.last + 1
        kind = candidate.get("type")
        if kind is None and "type" in candidate:
            outside.append(pages)
            continue
        piece = _piece(candidate, pages, types, locate)
        if piece is None or piece.number in numbers:
            return None
        pieces.append(piece)
        numbers.add(piece.number)
    complete = start == page_count + 1 and _MIN_PIECES <= len(pieces) <= _MAX_PIECES
    return PdfLot(tuple(pieces), tuple(outside)) if complete else None


def _range(value: Any, start: int, page_count: int) -> PdfPages | None:
    if not isinstance(value, dict):
        return None
    first, last = value.get("debut"), value.get("fin")
    if type(first) is int and type(last) is int and first == start <= last <= page_count:
        return PdfPages(first, last)
    return None


def _piece(
    candidate: dict[str, Any], pages: PdfPages, types: Set[str], locate: Locate
) -> PdfPiece | None:
    kind = candidate.get("type")
    number, anchor = candidate.get("numero"), candidate.get("ancre")
    if not isinstance(kind, str) or kind not in types:
        return None
    if not _short_text(number) or not _short_text(anchor):
        return None
    if not corroborates(number, anchor) or not locate(pages.first, anchor):
        return None
    return PdfPiece(pages, kind, normalize_number(number))


def _short_text(value: Any) -> TypeGuard[str]:
    return (
        isinstance(value, str)
        and len(value) <= _MAX_ANCHOR_LENGTH
        and "\x00" not in value
        and bool(value.strip())
    )


def normalize_number(value: str) -> str:
    return " ".join(value.casefold().split())
