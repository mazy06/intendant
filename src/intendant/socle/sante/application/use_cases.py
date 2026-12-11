"""Cas d'usage : état des dépendances."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from intendant.socle.sante.application.ports import HealthProbe
from intendant.socle.sante.domain.health import DependencyHealth, DependencyStatus, HealthReport


@dataclass(frozen=True, slots=True)
class CheckReadiness:
    """Interroge chaque sonde l'une après l'autre : O(n) sondes, durée bornée par la somme
    de leurs délais (2 s chacune pour les adaptateurs livrés)."""

    probes: Sequence[HealthProbe]

    def execute(self) -> HealthReport:
        return HealthReport(
            tuple(
                DependencyHealth(
                    probe.name,
                    DependencyStatus.OK if probe.check() else DependencyStatus.INDISPONIBLE,
                )
                for probe in self.probes
            )
        )
