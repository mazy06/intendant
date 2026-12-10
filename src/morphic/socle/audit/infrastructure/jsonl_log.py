"""Journal d'audit en JSON Lines : un événement par ligne, ajout seul, verrou exclusif.

Format : la forme canonique de l'événement plus son `hash`, clés triées, une ligne terminée
par `\\n`. Une ligne sans fin de ligne (écriture interrompue) est illisible : le journal la
signale à la vérification et refuse d'écrire derrière elle.
"""

from __future__ import annotations

import fcntl
import json
import os
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO

from morphic.socle.audit.application.errors import AuditLogError
from morphic.socle.audit.domain.journal import (
    AuditEntry,
    AuditEvent,
    CorruptRecord,
    next_event,
)

_CHUNK = 4096


class JsonlAuditLog:
    """Fichier `0600` dans un dossier `0700` dont le `.gitignore` exclut tout de Git."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def append(self, entry: AuditEntry, at: datetime) -> AuditEvent:
        """Verrou exclusif (`flock`) le temps de lire la dernière ligne et d'écrire la suivante.

        Lecture de la dernière ligne depuis la fin du fichier : O(taille de la ligne).
        """
        try:
            self._prepare_folder()
            descriptor = os.open(self._path, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
        except OSError as error:
            raise AuditLogError(f"{self._path.name} : journal d'audit non inscriptible") from error
        with os.fdopen(descriptor, "r+b") as stream:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            last = _last_line(stream)
            previous = None if last is None else self._parse_tail(last)
            event = next_event(previous, entry, at)
            stream.write(_serialize(event))
            stream.flush()
            os.fsync(stream.fileno())
        return event

    def records(self) -> Iterator[AuditEvent | CorruptRecord]:
        """Lecture en flux, ligne à ligne : O(1) en mémoire hors ligne courante."""
        try:
            stream = self._path.open("rb")
        except FileNotFoundError:
            return
        with stream:
            for number, raw in enumerate(stream, start=1):
                yield _parse(number, raw)

    def _parse_tail(self, raw: bytes) -> AuditEvent:
        record = _parse(0, raw)
        if isinstance(record, CorruptRecord):
            raise AuditLogError(
                f"{self._path.name} : dernier événement illisible, lancer `morphic audit verify`"
            )
        return record

    def _prepare_folder(self) -> None:
        folder = self._path.parent
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        ignore = folder / ".gitignore"
        if not ignore.exists():
            ignore.write_text("*\n", encoding="utf-8")


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


def _serialize(event: AuditEvent) -> bytes:
    document = {**event.canonical(), "hash": event.hash}
    line = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return (line + "\n").encode("ascii")


def _parse(number: int, raw: bytes) -> AuditEvent | CorruptRecord:
    if not raw.endswith(b"\n"):
        return CorruptRecord(number, "ligne incomplète (écriture interrompue)")
    try:
        document = json.loads(raw)
    except ValueError:
        return CorruptRecord(number, "JSON invalide")
    try:
        return AuditEvent(
            sequence=document["sequence"],
            timestamp=datetime.fromisoformat(document["timestamp"]),
            actor=document["actor"],
            org_unit=document["org_unit"],
            product=document["product"],
            action=document["action"],
            outcome=document["outcome"],
            details=tuple(sorted(document["details"].items())),
            previous_hash=document["previous_hash"],
            hash=document["hash"],
        )
    except (KeyError, TypeError, AttributeError, ValueError):
        return CorruptRecord(number, "événement hors format")


def _last_line(stream: BinaryIO) -> bytes | None:
    """Dernière ligne du fichier, fin de ligne comprise ; `None` si le fichier est vide."""
    size = stream.seek(0, os.SEEK_END)
    if size == 0:
        return None
    position, tail = size, b""
    while position > 0:
        step = min(_CHUNK, position)
        position -= step
        stream.seek(position)
        tail = stream.read(step) + tail
        cut = tail.rfind(b"\n", 0, len(tail) - 1)
        if cut != -1:
            return tail[cut + 1 :]
    return tail
