"""Adaptateurs `IngestionLedger` : empreintes prises en charge et quotas horaires.

Redis pour la démonstration et la production (partagé entre relèves et workers), SQLite
dans le pack pour la CLI sans Docker. Dans les deux cas, la réservation d'un quota est
atomique : deux relèves simultanées ne dépassent pas le quota.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

QUOTA_TTL_SECONDS = 2 * 3600  # une fenêtre d'une heure, gardée le temps de la suivante

# Réserve une place dans les deux compteurs (source, UO) si tous deux sont sous leur quota.
_RESERVE = """
local by_source = tonumber(redis.call('GET', KEYS[1]) or '0')
local by_unit = tonumber(redis.call('GET', KEYS[2]) or '0')
if by_source >= tonumber(ARGV[1]) or by_unit >= tonumber(ARGV[2]) then return 0 end
redis.call('INCR', KEYS[1]); redis.call('EXPIRE', KEYS[1], ARGV[3])
redis.call('INCR', KEYS[2]); redis.call('EXPIRE', KEYS[2], ARGV[3])
return 1
"""


class RedisIngestionLedger:
    def __init__(self, client: Any, prefix: str = "intendant:documents") -> None:
        self._client = client
        self._prefix = prefix
        self._reserve = client.register_script(_RESERVE)

    def claim(self, org_unit: str, fingerprint: str) -> bool:
        return bool(
            self._client.set(f"{self._prefix}:empreinte:{org_unit}:{fingerprint}", 1, nx=True)
        )

    def release(self, org_unit: str, fingerprint: str) -> None:
        self._client.delete(f"{self._prefix}:empreinte:{org_unit}:{fingerprint}")

    def reserve(
        self, org_unit: str, source: str, slot: str, source_quota: int, unit_quota: int
    ) -> bool:
        keys = [
            f"{self._prefix}:quota:{org_unit}:{source}:{slot}",
            f"{self._prefix}:quota:{org_unit}:{slot}",
        ]
        return bool(self._reserve(keys=keys, args=[source_quota, unit_quota, QUOTA_TTL_SECONDS]))


class SqliteIngestionLedger:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, isolation_level=None, timeout=30)
        self._db.executescript(
            "CREATE TABLE IF NOT EXISTS empreintes"
            " (uo TEXT, empreinte TEXT, PRIMARY KEY (uo, empreinte));"
            "CREATE TABLE IF NOT EXISTS quotas (cle TEXT PRIMARY KEY, nombre INTEGER NOT NULL);"
        )

    def claim(self, org_unit: str, fingerprint: str) -> bool:
        cursor = self._db.execute(
            "INSERT OR IGNORE INTO empreintes VALUES (?, ?)", (org_unit, fingerprint)
        )
        return cursor.rowcount == 1

    def release(self, org_unit: str, fingerprint: str) -> None:
        self._db.execute(
            "DELETE FROM empreintes WHERE uo = ? AND empreinte = ?", (org_unit, fingerprint)
        )

    def reserve(
        self, org_unit: str, source: str, slot: str, source_quota: int, unit_quota: int
    ) -> bool:
        by_source, by_unit = f"{org_unit}|{source}|{slot}", f"{org_unit}|{slot}"
        self._db.execute("BEGIN IMMEDIATE")
        try:
            counts = dict(
                self._db.execute(
                    "SELECT cle, nombre FROM quotas WHERE cle IN (?, ?)", (by_source, by_unit)
                ).fetchall()
            )
            if counts.get(by_source, 0) >= source_quota or counts.get(by_unit, 0) >= unit_quota:
                return False
            for key in (by_source, by_unit):
                self._db.execute(
                    "INSERT INTO quotas VALUES (?, 1)"
                    " ON CONFLICT (cle) DO UPDATE SET nombre = nombre + 1",
                    (key,),
                )
            return True
        finally:
            self._db.execute("COMMIT")

    def close(self) -> None:
        self._db.close()
