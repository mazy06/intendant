import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import pytest

from intendant.connaissances.application.results import Inspection, Plan
from intendant.connaissances.domain.catalog import Document, Entry
from intendant.connaissances.infrastructure.sqlite_catalog import SqliteCatalog

pytestmark = pytest.mark.contract
DOC = Document("source", "guide.md", "Guide", "fr", "fr/services", ("services",), "Texte.")


def test_catalog_compares_changes_with_an_exclusive_writer(tmp_path: Path) -> None:
    catalog = SqliteCatalog(tmp_path / "connaissances.sqlite")
    first = Plan(Inspection(1), {"source": Entry(DOC, frozenset({"u-1"}))}, "synchronise")
    result = catalog.reconcile(lambda: first)
    assert result.changes.added == ("source",)

    def revise() -> Plan:
        with (
            closing(sqlite3.connect(catalog.path, timeout=0)) as competing,
            pytest.raises(sqlite3.OperationalError, match="locked"),
        ):
            competing.execute("BEGIN IMMEDIATE")
        changed = replace(DOC, groups=("compta",))
        return replace(first, entries={"source": Entry(changed, frozenset({"u-2"}))})

    result = catalog.reconcile(revise)
    assert not result.changes.edited
    assert result.changes.access_changed == ("source",)


def test_catalog_rolls_back_when_preparation_fails(tmp_path: Path) -> None:
    catalog = SqliteCatalog(tmp_path / "connaissances.sqlite")
    valid = Plan(Inspection(1), {"source": Entry(DOC, frozenset({"u-1"}))}, "synchronise")
    catalog.reconcile(lambda: valid)

    def unavailable_audit() -> Plan:
        raise RuntimeError("journal indisponible")

    with pytest.raises(RuntimeError, match="journal indisponible"):
        catalog.reconcile(unavailable_audit)
    assert not catalog.reconcile(lambda: valid).changes.added
