"""Charge les références versionnées et valide les entrées avant l'exécution."""

import json
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from intendant.gouvernance.application.evaluation import Case, EvaluationError
from intendant.gouvernance.domain.evaluation import Baseline, Check, Scalar, Score, decimal_value

_MAX_CORPUS = 8 * 1024 * 1024


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class _Check(_Strict):
    valeur: Scalar
    tolerance: str | None = None

    def parsed(self) -> Check:
        if self.tolerance is None:
            return Check(self.valeur)
        tolerance = decimal_value(self.tolerance)
        if tolerance is None or tolerance < 0 or decimal_value(self.valeur) is None:
            raise EvaluationError("Une tolérance exige une valeur décimale et une marge positive.")
        return Check(self.valeur, tolerance)


class _Case(_Strict):
    id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")]
    uo: Annotated[str, Field(pattern=r"^[a-z0-9_-]+(?:/[a-z0-9_-]+)*$", max_length=256)]
    langue: Annotated[str, Field(pattern=r"^[a-z]{2}(?:-[A-Z]{2})?$")]
    format: Literal["pdf", "xml"]
    source: Annotated[str, Field(min_length=1, max_length=32_000)]
    attendus: Annotated[dict[str, _Check], Field(min_length=1, max_length=128)]
    rejeu: Annotated[list[dict[str, object]], Field(max_length=32)]

    def parsed(self) -> Case:
        return Case(
            self.id,
            self.uo,
            self.langue,
            self.source,
            self.format,
            {key: value.parsed() for key, value in self.attendus.items()},
            tuple(json.dumps(reply, ensure_ascii=False) for reply in self.rejeu),
        )


class _Score(_Strict):
    reussis: Annotated[int, Field(ge=0)]
    total: Annotated[int, Field(gt=0)]

    @model_validator(mode="after")
    def valid_count(self) -> "_Score":
        if self.reussis > self.total:
            raise ValueError("Nombre de succès supérieur au total.")
        return self


class _Baseline(_Strict):
    seuil: str
    tolerance_regression: str
    groupes: Annotated[dict[str, _Score], Field(min_length=1)]


def read_corpus(directory: Path) -> tuple[tuple[Case, ...], Baseline]:
    corpus = directory / "corpus.jsonl"
    baseline = directory / "reference.json"
    try:
        cases = _read_cases(corpus)
        limits = _Baseline.model_validate_json(_read_bounded(baseline))
    except (OSError, ValidationError):
        raise EvaluationError(
            "Corpus ou référence d'évaluation indisponible ou invalide."
        ) from None
    return cases, Baseline(
        _rate(limits.seuil),
        _rate(limits.tolerance_regression),
        {group: Score(score.reussis, score.total) for group, score in limits.groupes.items()},
    )


def _read_cases(file: Path) -> tuple[Case, ...]:
    cases = []
    ids: set[str] = set()
    for number, line in enumerate(_read_bounded(file).splitlines(), start=1):
        try:
            case = _Case.model_validate_json(line).parsed()
        except (ValidationError, EvaluationError):
            raise EvaluationError(f"Cas d'évaluation invalide à la ligne {number}.") from None
        if case.id in ids:
            raise EvaluationError(f"Identifiant de cas répété à la ligne {number}.")
        ids.add(case.id)
        cases.append(case)
    return tuple(cases)


def _read_bounded(path: Path) -> bytes:
    with path.open("rb") as stream:
        data = stream.read(_MAX_CORPUS + 1)
    if len(data) > _MAX_CORPUS:
        raise EvaluationError("Jeu d'évaluation trop volumineux.")
    return data


def _rate(value: str) -> Decimal:
    number = decimal_value(value)
    if number is None or not 0 <= number <= 1:
        raise EvaluationError("Les seuils d'évaluation doivent être compris entre 0 et 1.")
    return number
