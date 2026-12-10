"""Garde-fous communs à toute la suite de tests."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

PACKS = Path(__file__).resolve().parents[1] / "packs"


@pytest.fixture(autouse=True)
def _packs_du_depot_intacts() -> Iterator[None]:
    """Un test ne crée jamais d'état local (`.morphic/` : annuaire, audit) dans les packs du dépôt.

    Non-régression S4 : des tests résolvaient des secrets sur le pack de démonstration et
    remplissaient son journal d'audit, ensuite copié dans l'image Docker.
    """
    before = set(PACKS.glob("*/.morphic"))
    yield
    created = set(PACKS.glob("*/.morphic")) - before
    assert not created, f"état local créé dans le dépôt : {sorted(map(str, created))}"
