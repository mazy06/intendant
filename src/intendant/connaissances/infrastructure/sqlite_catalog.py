"""Catalogue local transactionnel, consommable par la future indexation."""

import json
import os
import sqlite3
import uuid
from collections.abc import Callable, Iterator, Mapping
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path

from intendant.connaissances.application.results import CatalogError, Plan, SyncResult
from intendant.connaissances.domain.catalog import Changes, Document, Entry, Revision
from intendant.connaissances.domain.search import Snapshot


def _revision(entry: Entry) -> Revision:
    content = asdict(entry.document)
    groups = content.pop("groups")
    unit = content.pop("unit")
    access = {"groupes": groups, "lecteurs_scim": sorted(entry.readers), "uo": unit}
    return Revision(
        json.dumps(content, ensure_ascii=False, sort_keys=True),
        json.dumps(access, ensure_ascii=False, sort_keys=True),
    )


@dataclass(frozen=True)
class SqliteCatalog:
    path: Path

    def reconcile(self, prepare: Callable[[], Plan]) -> SyncResult:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
            os.close(fd)
            with closing(sqlite3.connect(self.path, timeout=30)) as db, db:
                db.execute("PRAGMA secure_delete = ON")
                db.execute("BEGIN IMMEDIATE")
                db.execute(
                    "CREATE TABLE IF NOT EXISTS documents("
                    "id TEXT PRIMARY KEY, contenu TEXT NOT NULL, droits TEXT NOT NULL)"
                )
                plan = prepare()
                before = {
                    key: Revision(content, access)
                    for key, content, access in db.execute(
                        "SELECT id, contenu, droits FROM documents"
                    )
                }
                after = {key: _revision(entry) for key, entry in plan.entries.items()}
                changes = Changes.between(before, after)
                _apply(db, after, changes)
                return SyncResult(plan.inspection, changes, plan.status)
        except (OSError, sqlite3.Error):
            raise CatalogError("catalogue local indisponible") from None

    @contextmanager
    def snapshot(self) -> Iterator[Snapshot]:
        try:
            uri = self.path.resolve().as_uri() + "?mode=rw"
            with closing(sqlite3.connect(uri, uri=True, timeout=30)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                namespace = _identity(db)
                db.commit()
                db.execute("BEGIN IMMEDIATE")
                rows = db.execute("SELECT id, contenu, droits FROM documents ORDER BY id")
                try:
                    entries = {key: _entry(content, rights) for key, content, rights in rows}
                except (TypeError, ValueError, KeyError):
                    raise CatalogError("catalogue S29 illisible") from None
                yield Snapshot(namespace, entries)
        except (sqlite3.Error, OSError):
            raise CatalogError("catalogue S29 indisponible") from None


def _identity(db: sqlite3.Connection) -> str:
    db.execute(
        "CREATE TABLE IF NOT EXISTS identite_catalogue("
        "singleton INTEGER PRIMARY KEY CHECK(singleton = 1), namespace TEXT NOT NULL)"
    )
    row = db.execute("SELECT namespace FROM identite_catalogue WHERE singleton = 1").fetchone()
    if row is not None:
        return str(row[0])
    namespace = uuid.uuid4().hex
    db.execute("INSERT INTO identite_catalogue VALUES(1, ?)", (namespace,))
    return namespace


def _entry(raw_content: str, raw_rights: str) -> Entry:
    content = json.loads(raw_content)
    rights = json.loads(raw_rights)
    doc = Document(**content, groups=tuple(rights["groupes"]), unit=rights["uo"])
    readers = rights["lecteurs_scim"]
    if not isinstance(readers, list) or not all(isinstance(item, str) for item in readers):
        raise ValueError("lecteurs invalides")
    return Entry(doc, frozenset(readers))


def _apply(db: sqlite3.Connection, after: Mapping[str, Revision], changes: Changes) -> None:
    db.executemany("DELETE FROM documents WHERE id = ?", ((key,) for key in changes.deleted))
    changed = sorted(set(changes.added + changes.edited + changes.access_changed))
    db.executemany(
        "INSERT INTO documents (id, contenu, droits) VALUES (?, ?, ?) "
        "ON CONFLICT(id) DO UPDATE SET contenu=excluded.contenu, droits=excluded.droits",
        ((key, after[key].content, after[key].access) for key in changed),
    )
