"""Sélections persistantes, séparées des fichiers versionnés du pack."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from intendant.organisation.application.sectors import (
    RegisterConflictError,
    RegisterEntry,
    RegisterMove,
    RegisterUnavailableError,
)
from intendant.organisation.domain.sectors import Module, effective_sector

SECTOR_DATABASE = Path(".intendant") / "unit-sectors.sqlite"
_COLUMNS = "id, reference, title, stage, version"


@dataclass(frozen=True, slots=True)
class SqliteSectorSettings:
    path: Path

    def read(self) -> dict[str, str]:
        if not self.path.exists():
            return {}
        try:
            with closing(self._connect()) as db:
                return dict(db.execute("SELECT uo, sector FROM unit_sectors"))
        except sqlite3.Error:
            raise OSError("Secteurs indisponibles.") from None

    def choose(self, unit: str, sector: str | None) -> None:
        self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        try:
            with closing(self._connect()) as db, db:
                if sector is None:
                    db.execute("DELETE FROM unit_sectors WHERE uo = ?", (unit,))
                else:
                    db.execute(
                        "INSERT INTO unit_sectors VALUES (?, ?) "
                        "ON CONFLICT(uo) DO UPDATE SET sector = excluded.sector",
                        (unit, sector),
                    )
        except sqlite3.Error:
            raise OSError("Secteurs indisponibles.") from None

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path)
        try:
            db.execute(
                "CREATE TABLE IF NOT EXISTS unit_sectors "
                "(uo TEXT PRIMARY KEY, sector TEXT NOT NULL)"
            )
        except sqlite3.Error:
            db.close()
            raise
        return db


@dataclass(frozen=True, slots=True)
class SqliteSectorRegisters:
    settings: SqliteSectorSettings

    def list(self, unit: str, module: Module, offset: int, limit: int) -> list[RegisterEntry]:
        with self._transaction(unit, module) as db:
            rows = db.execute(
                f"SELECT {_COLUMNS} FROM sector_cases "  # noqa: S608 (colonnes constantes)
                "WHERE uo = ? AND module = ? ORDER BY rowid DESC LIMIT ? OFFSET ?",
                (unit, module, limit, offset),
            )
            return [RegisterEntry(*row) for row in rows]

    def add(
        self, unit: str, module: Module, reference: str, title: str, stage: str
    ) -> RegisterEntry:
        entry = RegisterEntry(uuid4().hex, reference, title, stage, 1)
        try:
            with self._transaction(unit, module, write=True) as db:
                db.execute(
                    "INSERT INTO sector_cases VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (entry.id, unit, module, reference, reference.casefold(), title, stage, 1),
                )
        except sqlite3.IntegrityError:
            raise RegisterConflictError("Cette référence existe déjà dans le registre.") from None
        return entry

    def move(self, unit: str, module: Module, change: RegisterMove) -> RegisterEntry:
        with self._transaction(unit, module, write=True) as db:
            row = db.execute(
                f"SELECT {_COLUMNS} FROM sector_cases "  # noqa: S608 (colonnes constantes)
                "WHERE uo = ? AND module = ? AND id = ?",
                (unit, module, change.id),
            ).fetchone()
            if row is None:
                raise RegisterUnavailableError
            current = RegisterEntry(*row)
            if current.version != change.version:
                raise RegisterConflictError("Le dossier a changé. Rechargez le registre.")
            if current.etape == change.etape:
                return current
            db.execute(
                "UPDATE sector_cases SET stage = ?, version = version + 1 WHERE id = ?",
                (change.etape, change.id),
            )
            return RegisterEntry(
                current.id, current.reference, current.intitule, change.etape, current.version + 1
            )

    @contextmanager
    def _transaction(
        self, unit: str, module: Module, *, write: bool = False
    ) -> Iterator[sqlite3.Connection]:
        if not self.settings.path.exists():
            raise RegisterUnavailableError
        try:
            with closing(self.settings._connect()) as db, db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS sector_cases "
                    "(id TEXT PRIMARY KEY, uo TEXT NOT NULL, module TEXT NOT NULL, "
                    "reference TEXT NOT NULL, reference_key TEXT NOT NULL, title TEXT NOT NULL, "
                    "stage TEXT NOT NULL, version INTEGER NOT NULL, "
                    "UNIQUE (uo, module, reference_key))"
                )
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                assigned = dict(db.execute("SELECT uo, sector FROM unit_sectors"))
                if module not in effective_sector(unit, assigned).modules:
                    raise RegisterUnavailableError
                yield db
        except sqlite3.IntegrityError:
            raise
        except sqlite3.Error:
            raise OSError("Registre indisponible.") from None
