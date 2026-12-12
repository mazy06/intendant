"""Évalue tout le corpus et conserve les compteurs global, par langue et par unité."""

from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from intendant.gouvernance.domain.evaluation import Baseline, Check, Score, Violation


class EvaluationError(Exception):
    """Le jeu de référence ou l'exécution ne peut fournir un score exploitable."""


@dataclass(frozen=True, slots=True)
class Case:
    id: str
    unit: str
    language: str
    source: str
    format: Literal["pdf", "xml"]
    checks: Mapping[str, Check]
    replay: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Report:
    scores: Mapping[str, Score]
    violations: list[Violation]
    failed_checks: Mapping[str, list[str]]
    baseline: Baseline


def evaluate(
    cases: tuple[Case, ...], baseline: Baseline, execute: Callable[[Case], Mapping[str, Any]]
) -> Report:
    if not cases:
        raise EvaluationError("Le corpus est vide.")
    totals: dict[str, Score] = defaultdict(lambda: Score(0, 0))
    failures: dict[str, list[str]] = {}
    for case in cases:
        result = execute(case)
        failed = sorted(
            name for name, check in case.checks.items() if not check.passes(result, name)
        )
        if failed:
            failures[case.id] = failed
        count = len(case.checks)
        for group in ("global", f"langue:{case.language}", f"uo:{case.unit}"):
            total = totals[group]
            totals[group] = Score(total.passed + count - len(failed), total.count + count)
    return Report(totals, baseline.violations(totals), failures, baseline)
