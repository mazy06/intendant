"""Persistance des traitements : checkpointer LangGraph Postgres, ou SQLite pour la démonstration.

L'adresse de la base peut contenir un mot de passe : elle n'apparaît dans aucun message.
"""

from __future__ import annotations

import fcntl
import os
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, ExitStack, contextmanager
from dataclasses import dataclass
from functools import partial
from hashlib import sha256
from pathlib import Path

import psycopg
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.sqlite import SqliteSaver
from psycopg.rows import DictRow, dict_row

from intendant.socle.orchestration.domain.run import OrchestrationError, RunData


class CheckpointStoreError(OrchestrationError):
    """Base des traitements injoignable ou inutilisable : aucun traitement ne démarre."""


@dataclass(frozen=True, slots=True)
class CheckpointStore:
    saver: BaseCheckpointSaver[str]
    close: Callable[[], None]
    lock: Callable[[str], AbstractContextManager[None]]

    def read_data(self, workflow: str, run_id: str) -> tuple[str, RunData] | None:
        config: RunnableConfig = {"configurable": {"thread_id": run_id, "checkpoint_ns": ""}}
        try:
            saved = self.saver.get_tuple(config)
        except (psycopg.Error, sqlite3.Error):
            raise CheckpointStoreError("base des traitements indisponible") from None
        if saved is None:
            return None
        values = saved.checkpoint["channel_values"]
        if values.get("workflow") != workflow or values.get("run_id") != run_id:
            return None
        return saved.checkpoint["id"], RunData(
            run_id, values["org_unit"], values["inputs"], values.get("data", {})
        )


def postgres_store(url: str) -> CheckpointStore:
    """Tables créées au premier usage (`setup`, idempotent)."""
    try:
        connection: psycopg.Connection[DictRow] = psycopg.Connection.connect(
            url, autocommit=True, prepare_threshold=0, row_factory=dict_row, connect_timeout=5
        )
        encoding = connection.execute("SHOW server_encoding").fetchone()
        if encoding is None or encoding["server_encoding"] != "UTF8":
            connection.close()
            # En SQL_ASCII, le texte revient en octets : le checkpointer ne retrouve plus le
            # dernier état et perd les reprises, sans erreur.
            raise CheckpointStoreError("base des traitements : encodage UTF8 exigé")
        saver = PostgresSaver(connection)
        saver.setup()
    except psycopg.Error:
        raise CheckpointStoreError("base des traitements (Postgres) injoignable") from None
    return CheckpointStore(saver, connection.close, partial(_postgres_lock, url))


def sqlite_store(path: Path) -> CheckpointStore:
    """Fichier local 0600, dossier exclu de Git ; un lien symbolique est refusé."""
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with _sqlite_lock(path, "setup"):
            ignore = path.parent / ".gitignore"
            if not ignore.exists():
                ignore.write_text("*\n", encoding="utf-8")
            os.close(os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600))
            connection = sqlite3.connect(path, check_same_thread=False)
            saver = SqliteSaver(connection)
            saver.setup()
    except (OSError, sqlite3.Error):
        raise CheckpointStoreError(f"{path.name} : base des traitements inutilisable") from None
    return CheckpointStore(saver, connection.close, partial(_sqlite_lock, path))


@contextmanager
def _postgres_lock(url: str, run_id: str) -> Iterator[None]:
    # Une connexion dédiée laisse le checkpointer écrire pendant que le verrou de session tient.
    key = int.from_bytes(sha256(run_id.encode()).digest()[:8], signed=True)
    with ExitStack() as stack:
        try:
            session = stack.enter_context(psycopg.connect(url, autocommit=True, connect_timeout=5))
            session.execute("SELECT pg_advisory_lock(%s)", (key,))
        except psycopg.Error:
            raise CheckpointStoreError("verrou de traitement (Postgres) indisponible") from None
        yield


@contextmanager
def _sqlite_lock(path: Path, run_id: str) -> Iterator[None]:
    # Les 256 partitions limitent le nombre de fichiers de verrouillage dans le pack.
    shard = sha256(run_id.encode()).hexdigest()[:2]
    lock = path.with_suffix(f".{shard}.lock")
    with ExitStack() as stack:
        try:
            fd = os.open(lock, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            stack.callback(os.close, fd)
            fcntl.flock(fd, fcntl.LOCK_EX)
        except OSError:
            raise CheckpointStoreError("verrou de traitement (SQLite) indisponible") from None
        yield
