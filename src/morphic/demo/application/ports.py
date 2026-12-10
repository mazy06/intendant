"""Ports du générateur de démonstration."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from morphic.demo.domain.documents import BusinessDocument, RenderedDocument
from morphic.demo.domain.model import DemoDataset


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
