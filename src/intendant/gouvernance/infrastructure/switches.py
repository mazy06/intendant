"""Pauses Documents partagées par l'API, la CLI et les workers du pack."""

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from intendant.gouvernance.domain.switches import Tool, ancestors


class Switches:
    def __init__(self, pack: Path) -> None:
        self._file = pack / ".intendant" / "governance-switches.sqlite"

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        try:
            with closing(sqlite3.connect(self._file, timeout=5)) as db, db:
                db.execute("""
                    CREATE TABLE IF NOT EXISTS pauses (
                        unit TEXT NOT NULL, tool TEXT NOT NULL, PRIMARY KEY (unit, tool)
                    )
                """)
                yield db
        except sqlite3.Error as error:
            raise OSError("État des traitements indisponible") from error

    def snapshot(self, unit: str) -> set[tuple[str, str]]:
        try:
            self._file.stat()
        except FileNotFoundError:
            return set()
        scope = ancestors(unit)
        placeholders = ",".join("?" for _ in scope)
        with self._connect() as db:
            return set(
                db.execute(
                    f"SELECT unit, tool FROM pauses WHERE unit IN ({placeholders})",  # noqa: S608
                    scope,
                )
            )

    def paused(self, unit: str, tool: str) -> bool:
        try:
            return any(current in ("produit", tool) for _, current in self.snapshot(unit))
        except OSError:
            return True

    def change(self, unit: str, tool: Tool, *, paused: bool, audit: Callable[[], None]) -> None:
        self._file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            command = (
                "INSERT OR IGNORE INTO pauses VALUES (?, ?)"
                if paused
                else "DELETE FROM pauses WHERE unit = ? AND tool = ?"
            )
            if db.execute(command, (unit, tool)).rowcount:
                audit()
