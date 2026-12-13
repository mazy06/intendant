"""Contrat de la projection fournisseur pour les deux magasins de traitements."""

from __future__ import annotations

import os
import sqlite3
import uuid
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any

import psycopg
import pytest
from psycopg import sql

from intendant.documents.application.supplier_index import SupplierEntry, SupplierQuery
from intendant.documents.domain.supplier_context import SupplierObservation, SupplierSource
from intendant.documents.infrastructure.supplier_index import Projection, SupplierIndex

pytestmark = pytest.mark.contract
_RUN = "document_recu-" + "0" * 32
_TAX = "FR17655830420"


@pytest.fixture(params=["sqlite", "postgres"])
def database(
    request: pytest.FixtureRequest, tmp_path: Path
) -> Iterator[tuple[str | Path, Callable[..., None]]]:
    if request.param == "sqlite":
        path = tmp_path / "workflow.sqlite"

        def execute(statement: str, params: tuple[str, ...] = ()) -> None:
            with closing(sqlite3.connect(path)) as db, db:
                db.execute(statement, params)

        yield path, execute
        return

    url = os.environ.get("INTENDANT_TEST_DATABASE_URL")
    if not url:
        pytest.skip("INTENDANT_TEST_DATABASE_URL absent")
    schema = f"supplier_test_{uuid.uuid4().hex}"
    scoped = psycopg.conninfo.make_conninfo(url, options=f"-csearch_path={schema}")

    def execute_pg(statement: str, params: tuple[str, ...] = ()) -> None:
        with psycopg.connect(scoped) as db:
            db.execute(statement.replace("?", "%s"), params)

    with psycopg.connect(url, autocommit=True) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            yield scoped, execute_pg
        finally:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


@pytest.fixture
def checkpoints(
    database: tuple[str | Path, Callable[..., None]],
) -> tuple[str | Path, Callable[..., None]]:
    address, execute = database
    execute(
        "CREATE TABLE checkpoints (thread_id TEXT, checkpoint_ns TEXT, checkpoint_id TEXT, "
        "PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id))"
    )
    execute("INSERT INTO checkpoints VALUES (?, '', '1')", (_RUN,))
    return address, execute


def test_projection_rejouable_et_filtree_par_unite_et_type(
    checkpoints: tuple[str | Path, Callable[..., None]],
) -> None:
    address, execute = checkpoints
    calls: list[str] = []
    state: tuple[str, tuple[SupplierEntry, ...]] | None = (
        "1",
        (
            SupplierEntry(
                "facture", SupplierObservation("Société", _TAX, SupplierSource(_RUN, "A", "fr"))
            ),
        ),
    )
    fail_projection = False

    @contextmanager
    def open_projection() -> Iterator[Projection]:
        def project(run_id: str) -> Any:
            calls.append(run_id)
            if fail_projection:
                raise OSError("checkpoint temporairement indisponible")
            return state

        yield project

    def search(index: SupplierIndex, unit: str, kind: str = "facture") -> list[str]:
        query = SupplierQuery(_TAX, "", ((unit, kind),), 0, 20)
        return [row.source.reference for row in index.search(query)]

    index = SupplierIndex(address, open_projection)
    assert search(index, "fr") == ["A"]
    assert search(index, "de") == []
    assert search(index, "fr", "avoir") == []
    assert search(SupplierIndex(address, open_projection), "fr") == ["A"]
    assert calls == [_RUN]

    entry = SupplierEntry(
        "facture", SupplierObservation("Société", _TAX, SupplierSource(_RUN, "B", "fr"))
    )
    state = "2", (entry,)
    execute("INSERT INTO checkpoints VALUES (?, '', '2')", (_RUN,))
    fail_projection = True
    with pytest.raises(OSError, match="index fournisseur indisponible"):
        search(index, "fr")
    fail_projection = False
    assert search(index, "fr") == ["B"]
    assert calls == [_RUN, _RUN, _RUN]

    state = None
    execute("DELETE FROM checkpoints WHERE thread_id = ?", (_RUN,))
    assert search(index, "fr") == []
