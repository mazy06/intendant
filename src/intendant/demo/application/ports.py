"""Ports du générateur de démonstration."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from intendant.demo.domain.documents import BusinessDocument, RenderedDocument
from intendant.demo.domain.injection import EntityLoad, InjectionReport
from intendant.demo.domain.model import DemoDataset


class DocumentRenderer(Protocol):
    def render(self, documents: Sequence[BusinessDocument]) -> tuple[RenderedDocument, ...]:
        """Un PDF qui réunit `documents` (un seul, sauf défaut « plusieurs documents »), avec
        la position de chaque champ attendu (page comptée depuis le début du fichier), et le
        format électronique : Factur-X embarqué dans le PDF, ou XML (CII, UBL, XRechnung) à
        côté. Les défauts du document sont rendus : scan, instructions cachées, duplicata."""
        ...


class DatasetWriter(Protocol):
    def write(self, dataset: DemoDataset, documents: Sequence[RenderedDocument], out: Path) -> None:
        """Écrit le jeu dans `out`. Lève `OutputNotOwnedError` si `out` contient des fichiers
        qu'une génération précédente n'a pas produits : rien n'est alors écrit."""
        ...


class DatasetReader(Protocol):
    def read(self, folder: Path) -> tuple[EntityLoad, ...]:
        """Chargements par entité d'un jeu écrit par `intendant demo generate`. Lève
        `DatasetNotFoundError` si `folder` n'en contient pas."""
        ...


class ErpInjector(Protocol):
    """ERP d'une entité. Rejouable : un objet déjà présent (même clé métier) n'est ni recréé ni
    modifié, il est compté comme existant."""

    @property
    def name(self) -> str: ...

    def inject(self, load: EntityLoad) -> InjectionReport:
        """Crée fournisseurs, produits, UO, puis commandes confirmées et leurs réceptions.
        Lève `ErpInjectionError` si l'ERP est injoignable ou refuse une écriture."""
        ...
