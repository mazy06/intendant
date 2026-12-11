"""Santé : agrégation de l'état des dépendances."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from intendant.socle.sante.public import (
    CheckReadiness,
    DependencyHealth,
    DependencyStatus,
    HealthReport,
    OverallStatus,
)

pytestmark = pytest.mark.unit


@dataclass
class _Probe:
    name: str
    answer: bool
    calls: int = 0

    def check(self) -> bool:
        self.calls += 1
        return self.answer


def test_ready_when_every_dependency_answers() -> None:
    report = CheckReadiness([_Probe("postgres", True), _Probe("redis", True)]).execute()

    assert report.ready
    assert report.status is OverallStatus.OK
    assert [d.status for d in report.dependencies] == [DependencyStatus.OK] * 2


def test_one_unavailable_dependency_degrades_and_others_are_still_checked() -> None:
    probes = [_Probe("redis", False), _Probe("postgres", True)]

    report = CheckReadiness(probes).execute()

    assert not report.ready
    assert report.status is OverallStatus.DEGRADE
    assert report.dependencies == (
        DependencyHealth("redis", DependencyStatus.INDISPONIBLE),
        DependencyHealth("postgres", DependencyStatus.OK),
    )
    assert [p.calls for p in probes] == [1, 1]


def test_without_dependency_the_platform_is_ready() -> None:
    assert HealthReport(()).ready
