"""Découpage déterministe et références de la recherche de connaissances."""

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass

from intendant.connaissances.domain.catalog import Document, Entry

MAX_CHARS = 420
MAX_RESULTS = 20
DIMENSIONS = 384
_COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.DOTALL)


@dataclass(frozen=True)
class Passage:
    start: int
    end: int
    text: str


@dataclass(frozen=True)
class Snapshot:
    namespace: str
    entries: Mapping[str, Entry]


@dataclass(frozen=True)
class Grant:
    document: str
    revision: str


@dataclass(frozen=True)
class IndexedPassage:
    grant: Grant
    title: str
    path: str
    language: str
    passage: Passage
    vector: tuple[float, ...]


@dataclass(frozen=True)
class Hit:
    document: str
    title: str
    path: str
    language: str
    passage: Passage
    distance: float
    unit: str | None = None
    authority: str | None = None
    valid_until: str | None = None


def grant(document: Document) -> Grant:
    data = (
        document.id,
        document.path,
        document.title,
        document.language,
        document.unit,
        document.text,
        document.metadata,
    )
    return Grant(document.id, hashlib.sha256(json.dumps(data).encode()).hexdigest())


def passages(text: str) -> tuple[Passage, ...]:
    result = []
    start = 0
    for comment in _COMMENT.finditer(text):
        result.extend(_windows(text, start, comment.start()))
        start = comment.end()
    result.extend(_windows(text, start, len(text)))
    return tuple(result)


def _windows(text: str, start: int, stop: int) -> list[Passage]:
    result = []
    while start < stop:
        end = min(start + MAX_CHARS, stop)
        if end < stop:
            point = text.rfind(" ", start + MAX_CHARS // 2, end)
            if point >= 0:
                end = point + 1
        raw = text[start:end]
        visible = raw.strip()
        if visible:
            left = start + len(raw) - len(raw.lstrip())
            result.append(Passage(left, left + len(visible), visible))
        start = end
    return result
