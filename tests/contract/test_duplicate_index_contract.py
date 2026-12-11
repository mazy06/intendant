"""Vérification du même index métier sur SQLite et PostgreSQL."""

from __future__ import annotations

import os
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from intendant.documents.application.ports import DuplicateIndex
from intendant.documents.domain.controls import DuplicateKey, duplicate_key
from intendant.documents.infrastructure.duplicate_index import (
    PostgresDuplicateIndex,
    SqliteDuplicateIndex,
)

pytestmark = pytest.mark.contract
FIELDS = {"numero": "FAC-42", "total_ttc": "120.00", "devise": "EUR"}


@pytest.fixture(params=["sqlite", "postgres"])
def open_index(request: pytest.FixtureRequest, tmp_path: Path) -> Callable[[], DuplicateIndex]:
    if request.param == "sqlite":
        return lambda: SqliteDuplicateIndex(tmp_path / "doublons.sqlite")
    url = os.environ.get("INTENDANT_TEST_DATABASE_URL")
    if not url:
        pytest.skip("INTENDANT_TEST_DATABASE_URL absent")
    return lambda: PostgresDuplicateIndex(url)


def _key(unit: str, amount: str = "120.00") -> DuplicateKey:
    key = duplicate_key(unit, "facture", "DE297331733", {**FIELDS, "total_ttc": amount})
    assert key is not None
    return key


def test_index_stable_au_rejeu_et_isole_par_uo(open_index: Callable[[], DuplicateIndex]) -> None:
    unit = "fr/" + uuid.uuid4().hex
    key = _key(unit)
    index = open_index()

    assert index.register(unit, "initial", key) is None
    assert index.register(unit, "copie", _key(unit, "120.01")) == "initial"
    assert index.register(unit, "autre", _key(unit, "120.03")) is None
    assert index.register(unit + "-soeur", "initial", key) is None

    after_restart = open_index()
    assert after_restart.register(unit, "initial", key) is None
    assert after_restart.register(unit, "copie", key) == "initial"


def test_deux_workers_ne_liberent_pas_deux_pieces_equivalentes(
    open_index: Callable[[], DuplicateIndex],
) -> None:
    unit = "fr/" + uuid.uuid4().hex
    barrier = Barrier(2, timeout=10)

    def register(reference: str, amount: str) -> str | None:
        index = open_index()
        barrier.wait()
        return index.register(unit, reference, _key(unit, amount))

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(register, "premiere", "120.00")
        second = pool.submit(register, "seconde", "120.01")
        outcomes = (first.result(timeout=15), second.result(timeout=15))
    assert outcomes in {(None, "premiere"), ("seconde", None)}
