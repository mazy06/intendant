"""Index fournisseur alimenté par les changements des checkpoints Documents."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterator, Sequence
from contextlib import AbstractContextManager, closing, contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime
from itertools import batched
from pathlib import Path
from typing import Any

import psycopg

from intendant.documents.application.supplier_index import SupplierEntry, SupplierQuery
from intendant.documents.domain.supplier_context import (
    SupplierDecision,
    SupplierObservation,
    SupplierSource,
)

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS document_supplier_pending (run_id TEXT PRIMARY KEY)""",
    """CREATE TABLE IF NOT EXISTS document_supplier_schema (version INTEGER PRIMARY KEY)""",
    """CREATE TABLE IF NOT EXISTS document_supplier_index (
        piece_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, revision TEXT NOT NULL,
        uo TEXT NOT NULL, kind TEXT NOT NULL, tva TEXT NOT NULL,
        nom TEXT NOT NULL, reference TEXT NOT NULL
    )""",
    """CREATE INDEX IF NOT EXISTS document_supplier_lookup
        ON document_supplier_index (tva, uo, kind, revision DESC, piece_id)""",
    """CREATE INDEX IF NOT EXISTS document_supplier_run ON document_supplier_index (run_id)""",
    """CREATE TABLE IF NOT EXISTS document_supplier_name_decisions (
        version TEXT PRIMARY KEY, payload TEXT NOT NULL
    )""",
)
_MARK = """INSERT INTO document_supplier_pending (run_id) VALUES ({row}.thread_id)
           ON CONFLICT (run_id) DO UPDATE SET run_id = excluded.run_id"""
_SEED = """INSERT INTO document_supplier_pending (run_id)
    SELECT DISTINCT thread_id FROM checkpoints
    WHERE checkpoint_ns = '' AND substr(thread_id, 1, 14) = 'document_recu-'
    ON CONFLICT (run_id) DO NOTHING"""
_PG_TRIGGER = """
CREATE OR REPLACE FUNCTION document_supplier_checkpoint() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.checkpoint_ns = '' AND substr(OLD.thread_id, 1, 14) = 'document_recu-' THEN
            {delete};
        END IF;
        RETURN OLD;
    END IF;
    IF NEW.checkpoint_ns = '' AND substr(NEW.thread_id, 1, 14) = 'document_recu-' THEN
        {write};
    END IF;
    RETURN NEW;
END;
$$
""".format(delete=_MARK.format(row="OLD"), write=_MARK.format(row="NEW"))
_INSERT = """INSERT INTO document_supplier_index
    (piece_id, run_id, revision, uo, kind, tva, nom, reference) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"""
_BATCH_SIZE = 64
_SCHEMA_LOCK = 172_839_178

Projection = Callable[[str], tuple[str, Sequence[SupplierEntry]] | None]
OpenProjection = Callable[[], AbstractContextManager[Projection]]
Execute = Callable[[str, Sequence[Any]], Any]


@dataclass(slots=True)
class SupplierIndex:
    database: str | Path = field(repr=False)
    open_projection: OpenProjection
    _ready: bool = field(default=False, init=False)

    def decisions(self, versions: tuple[str, ...]) -> dict[str, SupplierDecision]:
        if not versions:
            return {}
        try:
            if not self._ready:
                self._setup()
            placeholders = ", ".join("?" for _ in versions)
            with self._connection() as (_, execute):
                rows = execute(
                    f"SELECT version, payload FROM document_supplier_name_decisions "  # noqa: S608 (paramètres liés)
                    f"WHERE version IN ({placeholders})",
                    versions,
                ).fetchall()
            return {version: _read_decision(payload) for version, payload in rows}
        except (OSError, sqlite3.Error, psycopg.Error, ValueError):
            raise OSError("décisions fournisseur indisponibles") from None

    def record_decision(self, decision: SupplierDecision) -> SupplierDecision:
        try:
            if not self._ready:
                self._setup()
            payload = {**asdict(decision), "decide_le": decision.decide_le.isoformat()}
            with self._connection() as (db, execute), self._transaction(db, execute):
                execute(
                    "INSERT INTO document_supplier_name_decisions (version, payload) VALUES (?, ?) "
                    "ON CONFLICT (version) DO NOTHING",
                    (decision.version, json.dumps(payload)),
                )
                row = execute(
                    "SELECT payload FROM document_supplier_name_decisions WHERE version = ?",
                    (decision.version,),
                ).fetchone()
                return _read_decision(row[0])
        except (OSError, sqlite3.Error, psycopg.Error, ValueError):
            raise OSError("décision fournisseur non enregistrée") from None

    def search(self, query: SupplierQuery) -> tuple[SupplierObservation, ...]:
        if not query.scopes:
            return ()
        try:
            if not self._ready:
                self._setup()
            with self._connection() as (db, execute):
                pending = execute(
                    "SELECT run_id FROM document_supplier_pending ORDER BY run_id", ()
                ).fetchall()
                if pending:
                    with self.open_projection() as project:
                        for batch in batched((row[0] for row in pending), _BATCH_SIZE):
                            with self._transaction(db, execute):
                                self._refresh_batch(execute, batch, project)
                return _lookup(execute, query)
        except (OSError, sqlite3.Error, psycopg.Error):
            raise OSError("index fournisseur indisponible") from None

    def _setup(self) -> None:
        with self._connection() as (db, execute), self._transaction(db, execute):
            if isinstance(db, psycopg.Connection):
                execute("SELECT pg_advisory_xact_lock(?)", (_SCHEMA_LOCK,))
            for statement in _SCHEMA:
                execute(statement, ())
            seed = execute(
                "INSERT INTO document_supplier_schema (version) VALUES (1) "
                "ON CONFLICT DO NOTHING RETURNING version",
                (),
            ).fetchone()
            if seed:
                if isinstance(db, psycopg.Connection):
                    execute(_PG_TRIGGER, ())
                    execute(
                        "CREATE TRIGGER document_supplier_changed "
                        "AFTER INSERT OR UPDATE OR DELETE ON checkpoints FOR EACH ROW "
                        "EXECUTE FUNCTION document_supplier_checkpoint()",
                        (),
                    )
                else:
                    for event, row in (("INSERT", "NEW"), ("UPDATE", "NEW"), ("DELETE", "OLD")):
                        execute(
                            f"CREATE TRIGGER document_supplier_{event.lower()} AFTER {event} "
                            f"ON checkpoints WHEN {row}.checkpoint_ns = '' AND "
                            f"substr({row}.thread_id, 1, 14) = 'document_recu-' "
                            f"BEGIN {_MARK.format(row=row)}; END",
                            (),
                        )
                execute(_SEED, ())
        self._ready = True

    @contextmanager
    def _connection(self) -> Iterator[tuple[Any, Execute]]:
        if isinstance(self.database, Path):
            with closing(sqlite3.connect(self.database, timeout=30, isolation_level=None)) as db:
                yield db, db.execute
        else:
            with psycopg.connect(self.database, autocommit=True, connect_timeout=5) as pg:
                yield pg, lambda sql, params: pg.execute(sql.replace("?", "%s"), params)

    @contextmanager
    def _transaction(self, db: Any, execute: Execute) -> Iterator[None]:
        if isinstance(db, sqlite3.Connection):
            with db:
                execute("BEGIN IMMEDIATE", ())
                yield
        else:
            with db.transaction():
                yield

    def _refresh_batch(self, execute: Execute, batch: tuple[str, ...], project: Projection) -> None:
        placeholders = ", ".join("?" for _ in batch)
        lock = "" if isinstance(self.database, Path) else " FOR UPDATE"
        rows = execute(
            f"SELECT run_id FROM document_supplier_pending WHERE run_id IN ({placeholders}) "  # noqa: S608 (paramètres liés)
            f"ORDER BY run_id{lock}",
            batch,
        ).fetchall()
        for (run_id,) in rows:
            current = project(run_id)
            execute("DELETE FROM document_supplier_index WHERE run_id = ?", (run_id,))
            if current is not None:
                revision, entries = current
                for entry in entries:
                    value = entry.observation
                    source = value.source
                    execute(
                        _INSERT,
                        (
                            source.piece_id,
                            run_id,
                            revision,
                            source.uo,
                            entry.kind,
                            value.tva,
                            value.nom,
                            source.reference,
                        ),
                    )
            execute("DELETE FROM document_supplier_pending WHERE run_id = ?", (run_id,))


def _lookup(execute: Execute, query: SupplierQuery) -> tuple[SupplierObservation, ...]:
    pairs = ", ".join("(?, ?)" for _ in query.scopes)
    scopes = tuple(value for pair in query.scopes for value in pair)
    rows = execute(
        "SELECT nom, tva, piece_id, reference, uo FROM document_supplier_index AS i "  # noqa: S608 (paramètres liés)
        f"WHERE tva = ? AND piece_id <> ? AND (uo, kind) IN (VALUES {pairs}) "
        "AND NOT EXISTS (SELECT 1 FROM document_supplier_pending AS p WHERE p.run_id = i.run_id) "
        "ORDER BY revision DESC, piece_id LIMIT ? OFFSET ?",
        (query.tax, query.excluded_piece, *scopes, query.limit, query.offset),
    ).fetchall()
    return tuple(
        SupplierObservation(name, tax, SupplierSource(piece, reference, unit))
        for name, tax, piece, reference, unit in rows
    )


def _read_decision(payload: str) -> SupplierDecision:
    data = json.loads(payload)
    data["decide_le"] = datetime.fromisoformat(data["decide_le"])
    data["sources"] = tuple(
        SupplierObservation(item["nom"], item["tva"], SupplierSource(**item["source"]))
        for item in data["sources"]
    )
    return SupplierDecision(**data)
