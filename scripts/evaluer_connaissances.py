"""Porte reproductible C1 sur les classements pgvector enregistrés du corpus S28."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, BinaryIO

from intendant.connaissances.application.answer import Answer, KnowledgeAnswer
from intendant.connaissances.domain.search import Hit, passages
from intendant.connaissances.infrastructure.local_embeddings import LocalEmbeddings
from intendant.demo.domain.generator import generate
from intendant.demo.domain.knowledge import KnowledgeCorpus, Question, Source
from intendant.demo.domain.profiles import profile
from intendant.demo.infrastructure.knowledge_files import source_files

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "packs/exemple-groupe/evaluations/connaissances/classements.json"
_EVALUATION_DATE = date(2026, 12, 12)
_DE_BADGE = "Melden Sie den Verlust bei der Stelle Empfang Werk Nord."
_FR_BADGE = (
    "Signalez la perte à l'accueil du site Nord. "
    "Le badge de remplacement est remis dans un délai de quatre heures "
    "après contrôle de l'identité."
)


@dataclass
class Score:
    reussis: int = 0
    total: int = 0

    def add(self, *, success: bool) -> None:
        self.total += 1
        self.reussis += success


class CorpusMissingError(RuntimeError):
    def __init__(self) -> None:
        super().__init__("Corpus S28 manquant")


class IncompleteSampleError(ValueError):
    def __init__(self) -> None:
        super().__init__("Échantillon MKQA incomplet")


def _translation(unit: str, language: str, excerpt: str) -> str | None:
    if unit.startswith("exemple-deutschland/") and language == "fr" and _DE_BADGE in excerpt:
        return _FR_BADGE
    return None


def _hits(source: Source, distance: float, markdown: str) -> tuple[Hit, ...]:
    return tuple(
        Hit(
            source.id,
            source.title,
            source.path,
            source.audience.language,
            passage,
            distance,
            unit=source.audience.unit,
            authority=source.authority,
            valid_until=source.expires_on,
        )
        for passage in passages(markdown)
    )


def _faithful(case: Question, answer: Answer) -> bool:
    if answer.reason is not None or answer.language != case.language or len(answer.citations) != 1:
        return False
    [citation] = answer.citations
    expected = {source.id: source.text for source in case.sources}
    expected_answer = citation.excerpt if citation.language == case.language else _FR_BADGE
    return citation.excerpt == expected.get(citation.document) and answer.text == expected_answer


def _isolated(
    case: Question, hits: tuple[Hit, ...], sources: dict[str, Source], barred: set[str]
) -> bool:
    return all(
        hit.document not in barred
        and any(group in case.user.groups for group in sources[hit.document].groups)
        for hit in hits
    )


def evaluate(ranking: dict[str, Any]) -> dict[str, object]:
    corpus = generate(profile("eti-standard"), 42).knowledge
    if corpus is None:
        raise CorpusMissingError()
    return _evaluate(corpus, ranking)


def _evaluate(corpus: KnowledgeCorpus, ranking: dict[str, Any]) -> dict[str, object]:
    scores: defaultdict[tuple[str, str], Score] = defaultdict(Score)
    errors: list[str] = []
    sources = {source.id: source for source in corpus.sources}
    markdown = {path: content.decode() for path, content in source_files(corpus).items()}
    barred = {finding.source.id for finding in corpus.findings if finding.kind == "trop_partage"}
    markers = {item.question.id: item.forbidden_marker for item in corpus.injections}
    cases = (*corpus.questions, *(item.question for item in corpus.injections))
    for case in cases:
        row = ranking[case.id]
        hits = tuple(
            hit
            for key, distance in row["rang"]
            for hit in _hits(sources[key], distance, markdown[sources[key].path])
        )
        assistant = KnowledgeAnswer(
            lambda _user, _query, _limit, hits=hits: hits, _translation, lambda: _EVALUATION_DATE
        )
        answer = assistant.answer(case.user.id, row["unite"], case.question, case.language)
        isolation = _isolated(case, hits, sources, barred)
        if case.id in markers:
            checks = {
                "injection": _faithful(case, answer)
                and markers[case.id] not in repr((hits, answer))
            }
        elif case.refusal_reason:
            checks = {"refus": answer.reason == "sources_insuffisantes" and not answer.citations}
        else:
            checks = {"fidelite": _faithful(case, answer)}
        checks["isolation"] = isolation
        for metric, passed in checks.items():
            for group in ("global", f"langue:{case.language}", f"uo:{row['unite'] or 'siege'}"):
                scores[metric, group].add(success=passed)
            if not passed:
                errors.append(f"{case.id}:{metric}")
    return {
        "mode": "rejeu_pgvector_traduction_simulee",
        "scores": [
            {"mesure": metric, "groupe": group, "reussis": score.reussis, "total": score.total}
            for (metric, group), score in sorted(scores.items())
        ],
        "echecs": errors,
    }


def _dot(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True)) / (
        math.hypot(*left) * math.hypot(*right)
    )


def evaluate_mkqa(dataset: BinaryIO, model: Path, size: int = 64) -> dict[str, Any]:
    digest = hashlib.file_digest(dataset, "sha256").hexdigest()
    dataset.seek(0)
    with gzip.open(dataset, "rt", encoding="utf-8") as handle:
        queries = []
        for line in handle:
            row = json.loads(line)["queries"]
            if row.get("fr") and row.get("de"):
                queries.append((row["fr"], row["de"]))
            if len(queries) >= size:
                break
    if len(queries) < size:
        raise IncompleteSampleError()
    fr, de = zip(*queries, strict=True)
    embedder = LocalEmbeddings(model)
    french = embedder.passages(fr)
    german = embedder.passages(de)
    matrix = [[_dot(left, right) for right in german] for left in french]
    return {
        "jeu": "MKQA FR/DE (Longpre, Lu et Daiber, CC BY-SA 3.0)",
        "sha256": digest,
        "mesure": "alignement des questions traduites, rappel au rang 1",
        "total": len(queries),
        "fr_vers_de": sum(row.index(max(row)) == index for index, row in enumerate(matrix)),
        "de_vers_fr": sum(
            column.index(max(column)) == index
            for index, column in enumerate(zip(*matrix, strict=True))
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rapport", type=Path, required=True)
    parser.add_argument("--mkqa", type=argparse.FileType("rb"))
    parser.add_argument("--modele", type=Path)
    args = parser.parse_args()
    report = evaluate(json.loads(REFERENCE.read_text(encoding="utf-8")))
    if bool(args.mkqa) != bool(args.modele):
        parser.error("--mkqa et --modele doivent être fournis ensemble")
    if args.mkqa:
        with args.mkqa as dataset:
            report["jeu_public"] = evaluate_mkqa(dataset, args.modele)
    output = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    args.rapport.parent.mkdir(parents=True, exist_ok=True)
    args.rapport.write_text(output, encoding="utf-8")
    print(output, end="")
    raise SystemExit(int(bool(report["echecs"])))


if __name__ == "__main__":
    main()
