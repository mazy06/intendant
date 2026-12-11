"""Index S17 sur des empreintes, avec enregistrement concurrent et rejeu stable."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import psycopg

from intendant.documents.domain.controls import DuplicateKey

_TABLE = """CREATE TABLE IF NOT EXISTS document_duplicates (
    uo TEXT NOT NULL, reference TEXT NOT NULL, group_key TEXT NOT NULL,
    amount_key TEXT NOT NULL, duplicate_of TEXT,
    PRIMARY KEY (uo, reference)
)"""
_INDEX = """CREATE INDEX IF NOT EXISTS document_duplicates_lookup
    ON document_duplicates (uo, group_key, amount_key, reference)"""
_FIND = "SELECT duplicate_of FROM document_duplicates WHERE uo = ? AND reference = ?"
_MATCH = """SELECT reference FROM document_duplicates
    WHERE uo = ? AND group_key = ? AND amount_key IN (?, ?, ?) AND duplicate_of IS NULL
    ORDER BY reference LIMIT 1"""
_INSERT = """INSERT INTO document_duplicates (uo, reference, group_key, amount_key, duplicate_of)
    VALUES (?, ?, ?, ?, ?) ON CONFLICT (uo, reference) DO NOTHING"""
_SCHEMA_LOCK = 172_839_177


def _register(
    execute: Callable[..., Any], unit: str, reference: str, key: DuplicateKey
) -> str | None:
    row = execute(_FIND, (unit, reference)).fetchone()
    if row is not None:
        return row[0] if isinstance(row[0], str) else None
    amount, before, after = key.amounts()
    match = execute(_MATCH, (unit, key.group, amount, before, after)).fetchone()
    execute(_INSERT, (unit, reference, key.group, amount, match[0] if match else None))
    saved = execute(_FIND, (unit, reference)).fetchone()
    return saved[0] if saved is not None and isinstance(saved[0], str) else None


@dataclass(frozen=True, slots=True)
class SqliteDuplicateIndex:
    path: Path

    def register(self, org_unit: str, reference: str, key: DuplicateKey) -> str | None:
        try:
            self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            os.close(os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600))
            with closing(sqlite3.connect(self.path, timeout=30, isolation_level=None)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                db.execute(_TABLE)
                db.execute(_INDEX)
                return _register(db.execute, org_unit, reference, key)
        except (OSError, sqlite3.Error):
            raise OSError("index de doublons indisponible") from None


@dataclass(slots=True)
class PostgresDuplicateIndex:
    url: str = field(repr=False)
    _ready: bool = field(default=False, init=False)

    def register(self, org_unit: str, reference: str, key: DuplicateKey) -> str | None:
        try:
            with psycopg.connect(self.url, autocommit=True, connect_timeout=5) as db:
                if not self._ready:
                    with db.transaction():
                        db.execute("SELECT pg_advisory_xact_lock(%s)", (_SCHEMA_LOCK,))
                        db.execute(_TABLE)
                        db.execute(_INDEX)
                    self._ready = True
                lock = int.from_bytes(bytes.fromhex(key.group[:16]), signed=True)
                with db.transaction():
                    db.execute("SELECT pg_advisory_xact_lock(%s)", (lock,))
                    return _register(
                        lambda sql, params: db.execute(sql.replace("?", "%s"), params),
                        org_unit,
                        reference,
                        key,
                    )
        except psycopg.Error:
            raise OSError("index de doublons indisponible") from None
