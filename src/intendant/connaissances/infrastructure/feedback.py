"""Enregistre les retours sur une réponse émise au même compte."""

import json
import os
import sqlite3
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import uuid4

from intendant.connaissances.application.answer import Answer
from intendant.connaissances.application.results import CatalogError

_PENDING_TTL = 3600


@dataclass(frozen=True)
class SqliteFeedback:
    path: Path

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
            os.close(fd)
            with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
                db.execute("PRAGMA secure_delete = ON")
                db.execute(
                    "CREATE TABLE IF NOT EXISTS feedback("
                    "id TEXT PRIMARY KEY, acteur TEXT NOT NULL, "
                    "date INTEGER NOT NULL, candidat TEXT NOT NULL, utile INTEGER)"
                )
                yield db
        except (OSError, sqlite3.Error):
            raise CatalogError("stockage du retour indisponible") from None

    def save(self, actor: str, question: str, answer: Answer) -> str:
        identifier = uuid4().hex
        now = int(time.time())
        payload = json.dumps({"question": question, **asdict(answer)}, ensure_ascii=False)
        with self._open() as db:
            db.execute(
                "DELETE FROM feedback WHERE utile IS NULL AND date < ?", (now - _PENDING_TTL,)
            )
            db.execute(
                "INSERT INTO feedback VALUES (?, ?, ?, ?, NULL)", (identifier, actor, now, payload)
            )
        return identifier

    def rate(self, actor: str, identifier: str, *, useful: bool) -> bool:
        with self._open() as db:
            change = db.execute(
                "UPDATE feedback SET utile = ? WHERE id = ? AND acteur = ? AND date >= ?",
                (useful, identifier, actor, int(time.time()) - _PENDING_TTL),
            )
            return change.rowcount == 1
