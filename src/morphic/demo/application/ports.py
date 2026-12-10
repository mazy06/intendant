"""Ports du générateur de démonstration."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from morphic.demo.domain.model import DemoDataset


class DatasetWriter(Protocol):
    def write(self, dataset: DemoDataset, out: Path) -> None:
        """Écrit le jeu dans `out`. Lève `OutputNotOwnedError` si `out` contient des fichiers
        qu'une génération précédente n'a pas produits : rien n'est alors écrit."""
        ...
