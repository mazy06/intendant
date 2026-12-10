"""Ports du générateur de démonstration."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from morphic.demo.domain.documents import BusinessDocument, RenderedDocument
from morphic.demo.domain.model import DemoDataset


class DocumentRenderer(Protocol):
    def render(self, document: BusinessDocument) -> RenderedDocument:
        """PDF du document avec la position de chaque champ attendu, et son format
        électronique : Factur-X embarqué dans le PDF, ou XML (CII, UBL, XRechnung) à côté."""
        ...


class DatasetWriter(Protocol):
    def write(self, dataset: DemoDataset, documents: Sequence[RenderedDocument], out: Path) -> None:
        """Écrit le jeu dans `out`. Lève `OutputNotOwnedError` si `out` contient des fichiers
        qu'une génération précédente n'a pas produits : rien n'est alors écrit."""
        ...
