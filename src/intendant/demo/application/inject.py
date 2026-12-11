"""Cas d'usage : injecter un jeu généré dans les ERP des entités (S12, ADR-0014)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from intendant.demo.application.ports import DatasetReader, ErpInjector
from intendant.demo.domain.injection import InjectionReport


class DatasetNotFoundError(Exception):
    """Le dossier ne contient pas de jeu écrit par `intendant demo generate`."""


class ErpInjectionError(Exception):
    """L'ERP est injoignable ou a refusé une écriture."""


@dataclass(frozen=True)
class InjectionResult:
    reports: tuple[InjectionReport, ...]
    skipped: tuple[str, ...]
    """Entités sans ERP configuré : rien n'a été injecté pour elles."""


class InjectDemoGroup:
    def __init__(self, reader: DatasetReader, erps: Mapping[str, ErpInjector]) -> None:
        """`erps` : ERP de chaque entité, par chemin d'entité (`exemple-france`)."""
        self._reader = reader
        self._erps = erps

    def execute(self, folder: Path) -> InjectionResult:
        """Injecte entité par entité ; s'arrête à la première `ErpInjectionError`. Rejouer
        après un échec reprend là où l'injection s'est arrêtée."""
        reports: list[InjectionReport] = []
        skipped: list[str] = []
        for load in self._reader.read(folder):
            erp = self._erps.get(load.entity)
            if erp is None:
                skipped.append(load.entity)
            else:
                reports.append(erp.inject(load))
        return InjectionResult(tuple(reports), tuple(skipped))
