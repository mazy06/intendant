"""Quota des lectures MCP partagé par les processus qui servent le même pack."""

import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

_WINDOW_SECONDS = 60


@dataclass(frozen=True, slots=True)
class McpReadQuota:
    file: Path
    limit: int

    def __call__(self, subject: str, client: str) -> bool:
        now = int(time.time())
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.file)) as conn, conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS quotas ("
                    "subject TEXT, client TEXT, expires INTEGER NOT NULL, used INTEGER NOT NULL, "
                    "PRIMARY KEY (subject, client))"
                )
                row = conn.execute(
                    "INSERT INTO quotas VALUES (?, ?, ?, 1) "
                    "ON CONFLICT(subject, client) DO UPDATE SET "
                    "expires=CASE WHEN expires <= ? THEN excluded.expires ELSE expires END, "
                    "used=CASE WHEN expires <= ? THEN 1 ELSE used + 1 END "
                    "WHERE expires <= ? OR used < ? RETURNING used",
                    (subject, client, now + _WINDOW_SECONDS, now, now, now, self.limit),
                ).fetchone()
        except sqlite3.Error:
            raise OSError("quota MCP indisponible") from None
        return row is not None
