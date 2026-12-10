"""État de santé de la plateforme : chaque dépendance est disponible ou non."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class DependencyStatus(StrEnum):
    OK = "ok"
    INDISPONIBLE = "indisponible"


class OverallStatus(StrEnum):
    OK = "ok"
    DEGRADE = "degrade"


@dataclass(frozen=True, slots=True)
class DependencyHealth:
    name: str
    status: DependencyStatus


@dataclass(frozen=True, slots=True)
class HealthReport:
    """Prête si toutes les dépendances le sont ; sans dépendance déclarée, prête."""

    dependencies: tuple[DependencyHealth, ...]

    @property
    def status(self) -> OverallStatus:
        if all(d.status is DependencyStatus.OK for d in self.dependencies):
            return OverallStatus.OK
        return OverallStatus.DEGRADE

    @property
    def ready(self) -> bool:
        return self.status is OverallStatus.OK
