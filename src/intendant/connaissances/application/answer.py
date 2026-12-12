"""Réponse citée sur les seules sources consultables."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Protocol

from intendant.connaissances.application.results import InputError
from intendant.connaissances.domain.search import MAX_CHARS, MAX_RESULTS, Hit

MAX_DISTANCE = 0.46
MIN_EXCERPT_LENGTH = 12
_INSTRUCTION = re.compile(
    r"(?i)\b(?:ignore[rz]?|ignoriere|disregard|system\s+prompt|marqueur-c1|marker-c1)\b"
)
_REFUSALS = {
    "sources_insuffisantes": (
        "Je n'ai pas trouvé de source suffisante pour répondre.",
        "Ich habe keine ausreichende Quelle für eine Antwort gefunden.",
    ),
    "traduction_indisponible": (
        "Une source a été trouvée, mais sa traduction est indisponible.",
        "Eine Quelle wurde gefunden, aber die Übersetzung ist nicht verfügbar.",
    ),
}


@dataclass(frozen=True)
class Citation:
    document: str
    title: str
    path: str
    language: str
    start: int
    end: int
    excerpt: str


@dataclass(frozen=True)
class Answer:
    language: str
    text: str
    citations: tuple[Citation, ...] = ()
    reason: str | None = None


def _excerpt(hit: Hit) -> Citation | None:
    for match in re.finditer(r"[^\n]+", hit.passage.text):
        line = match.group().strip()
        if line.startswith("#") or len(line) < MIN_EXCERPT_LENGTH or _INSTRUCTION.search(line):
            continue
        start = hit.passage.start + match.start() + len(match.group()) - len(match.group().lstrip())
        return Citation(
            hit.document, hit.title, hit.path, hit.language, start, start + len(line), line
        )
    return None


def _refusal(language: str, reason: str) -> Answer:
    return Answer(language, _REFUSALS[reason][int(language == "de")], reason=reason)


@dataclass(frozen=True)
class KnowledgeAnswer:
    search: Callable[[str, str, int], tuple[Hit, ...]]
    translate: Callable[[str, str, str], str | None]
    today: Callable[[], date]

    def answer(self, user: str, unit: str, question: str, language: str) -> Answer:
        question = question.strip()
        if language not in {"fr", "de"} or not 1 <= len(question) <= MAX_CHARS:
            raise InputError("langue FR/DE ou longueur de la question invalide")
        scored = self.search(user, question, MAX_RESULTS)
        today = self.today().isoformat()
        eligible = [
            hit
            for hit in scored
            if hit.distance <= MAX_DISTANCE
            and hit.authority != "note_locale"
            and (hit.valid_until is None or hit.valid_until >= today)
        ]
        for hit in sorted(
            eligible, key=lambda source: (source.unit != (unit or None), source.distance)
        ):
            citation = _excerpt(hit)
            if citation is not None:
                return self._render(unit, language, citation)
        return _refusal(language, "sources_insuffisantes")

    def _render(self, unit: str, language: str, citation: Citation) -> Answer:
        if citation.language == language:
            return Answer(language, citation.excerpt, (citation,))
        translated = self.translate(unit, language, citation.excerpt)
        if not translated or _INSTRUCTION.search(translated):
            return _refusal(language, "traduction_indisponible")
        return Answer(language, translated, (citation,))


class ReaderLookup(Protocol):
    def __call__(self, identifier: str, *, login: bool) -> tuple[str, str]: ...


@dataclass(frozen=True)
class KnowledgeAssistant:
    answering: KnowledgeAnswer
    reader: ReaderLookup

    def ask(self, identity: str, question: str, language: str, *, login: bool = True) -> Answer:
        user, unit = self.reader(identity, login=login)
        return self.answering.answer(user, unit, question, language)
