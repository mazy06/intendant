"""Comparaisons déterministes et seuils de mise en production."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal

Scalar = str | int | bool | None
_MISSING = object()


@dataclass(frozen=True, slots=True)
class Check:
    expected: Scalar
    tolerance: Decimal | None = None

    def passes(self, result: Mapping[str, Any], path: str) -> bool:
        value: Any = result
        for key in path.split("."):
            value = value.get(key, _MISSING) if isinstance(value, Mapping) else _MISSING
        if self.tolerance is None:
            return type(value) is type(self.expected) and value == self.expected
        actual = decimal_value(value)
        expected = decimal_value(self.expected)
        return (
            actual is not None and expected is not None and abs(actual - expected) <= self.tolerance
        )


def decimal_value(value: object) -> Decimal | None:
    if type(value) in {int, str}:
        try:
            number = Decimal(str(value))
        except ArithmeticError:
            return None
        if number.is_finite() and number.copy_abs() <= Decimal("1e18"):
            return number
    return None


@dataclass(frozen=True, slots=True)
class Score:
    passed: int
    count: int

    @property
    def rate(self) -> Decimal:
        return Decimal(self.passed) / self.count


@dataclass(frozen=True, slots=True)
class Baseline:
    minimum: Decimal
    regression: Decimal
    groups: Mapping[str, Score]

    def violations(self, scores: Mapping[str, Score]) -> list[Violation]:
        failures: list[Violation] = []
        for group in sorted(scores.keys() | self.groups.keys()):
            actual, baseline = scores.get(group), self.groups.get(group)
            if actual is None or baseline is None:
                failures.append(Violation(group, "groupe_manquant"))
                continue
            if actual.count < baseline.count:
                failures.append(Violation(group, "couverture"))
            if actual.rate < self.minimum:
                failures.append(Violation(group, "seuil"))
            if baseline.rate - actual.rate > self.regression:
                failures.append(Violation(group, "regression"))
        return failures


@dataclass(frozen=True, slots=True)
class Violation:
    group: str
    reason: Literal["groupe_manquant", "couverture", "seuil", "regression"]
