"""Persistance atomique des demandes et décisions de brouillon MCP."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from intendant.documents.application.draft_requests import DraftGrant, DraftVersion, GrantState


@dataclass(frozen=True, slots=True)
class SqliteDraftGrants:
    file: Path

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.file)) as conn, conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS draft_grants ("
                    "unit TEXT NOT NULL, piece TEXT NOT NULL, version INTEGER NOT NULL,"
                    "state TEXT NOT NULL, client TEXT NOT NULL, requester TEXT NOT NULL,"
                    "reviewer TEXT, PRIMARY KEY (unit, piece, version))"
                )
                yield conn
        except sqlite3.Error:
            raise OSError("demandes de brouillon indisponibles") from None

    def get(self, key: DraftVersion) -> DraftGrant | None:
        with self._connect() as conn:
            return self._get(conn, key)

    def create(self, key: DraftVersion, grant: DraftGrant, actor: str) -> DraftGrant:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO draft_grants (unit, piece, version, state, client, requester) "
                "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(unit, piece, version) DO NOTHING",
                (key.unit, key.reference, key.version, grant.state, grant.client, actor),
            )
            stored = self._get(conn, key)
            if stored is None:
                raise OSError("demande de brouillon introuvable après insertion")
            return stored

    def decide(self, key: DraftVersion, state: GrantState, actor: str) -> bool:
        with self._connect() as conn:
            result = conn.execute(
                "UPDATE draft_grants SET state = ?, reviewer = ? "
                "WHERE unit = ? AND piece = ? AND version = ? AND "
                "(state = 'en_attente_validation' OR (state = 'autorisee' AND reviewer IS NULL))",
                (state, actor, key.unit, key.reference, key.version),
            )
            return result.rowcount == 1

    @staticmethod
    def _get(conn: sqlite3.Connection, key: DraftVersion) -> DraftGrant | None:
        row = conn.execute(
            "SELECT state, client, reviewer FROM draft_grants "
            "WHERE unit = ? AND piece = ? AND version = ?",
            (key.unit, key.reference, key.version),
        ).fetchone()
        return (
            DraftGrant(cast(GrantState, row[0]), row[1], reviewed=row[2] is not None)
            if row
            else None
        )
