"""Lecture bornée des fichiers Markdown/TXT déclarés, sans suivre les liens."""

import json
import os
import re
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from typing import Any

from intendant.connaissances.application.results import InputError
from intendant.connaissances.domain.catalog import Document

INDEX = "index.jsonl"
MAX_PATH_DEPTH = 16
MAX_GROUP_NAME = 128
MAX_INDEX_BYTES = 2 * 1024 * 1024
MAX_FILE_BYTES = 1024 * 1024
MAX_TOTAL_BYTES = 32 * 1024 * 1024
DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}")
_METADATA = ("pays", "type", "theme", "autorite", "valide_jusqu_au")


@contextmanager
def _directory(path: Path | str, parent: int | None = None) -> Iterator[int]:
    fd = os.open(path, DIRECTORY_FLAGS, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


def _read_file(root: int, parts: tuple[str, ...], limit: int) -> bytes:
    name, *rest = parts
    if rest:
        with _directory(name, root) as child:
            return _read_file(child, tuple(rest), limit)
    fd = os.open(name, FILE_FLAGS, dir_fd=root)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
            raise InputError("fichier non régulier ou trop volumineux")
        content = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
        if len(content) > limit or before.st_mtime_ns != after.st_mtime_ns:
            raise InputError("fichier modifié pendant la lecture ou trop volumineux")
        return content


def _path(raw: str) -> tuple[str, ...]:
    parts = raw.split("/")
    if parts[0] == "connaissances":
        parts = parts[1:]
    if not parts or any(part in {"", ".", ".."} for part in parts):
        raise InputError("chemin hors du dossier")
    if len(parts) > MAX_PATH_DEPTH or PurePosixPath(parts[-1]).suffix.lower() not in {
        ".md",
        ".txt",
    }:
        raise InputError("chemin trop profond ou format de document inconnu")
    return tuple(parts)


def _required(row: dict[str, Any], key: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise InputError(f"champ {key} manquant ou invalide")
    return value


def _optional(row: dict[str, Any], key: str) -> str | None:
    return None if row.get(key) is None else _required(row, key)


def _groups(raw: object) -> tuple[str, ...]:
    if not isinstance(raw, list) or not all(
        isinstance(group, str) and group.strip() and len(group) <= MAX_GROUP_NAME for group in raw
    ):
        raise InputError("champ groupes_lecteurs invalide")
    return tuple(sorted(set(raw)))


def _document(root: int, row: dict[str, Any], remaining: int) -> tuple[Document, int]:
    key = _required(row, "id")
    if not _ID.fullmatch(key):
        raise InputError("identifiant invalide")
    parts = _path(_required(row, "fichier"))
    if "uo" not in row:
        raise InputError("champ uo requis (null pour le groupe)")
    raw = _read_file(root, parts, min(remaining, MAX_FILE_BYTES))
    return Document(
        key,
        "/".join(parts),
        _required(row, "titre"),
        _required(row, "langue"),
        _optional(row, "uo"),
        _groups(row.get("groupes_lecteurs")),
        raw.decode("utf-8"),
        tuple((field, _optional(row, field)) for field in _METADATA),
    ), len(raw)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise InputError("clé JSON dupliquée")
    return result


def _parse_document(root: int, text: bytes, budget: int) -> tuple[Document, int]:
    row = json.loads(text.decode("utf-8"), object_pairs_hook=_unique_object)
    if not isinstance(row, dict):
        raise InputError("objet JSON attendu")
    return _document(root, row, budget)


def _documents(root: int, index: bytes) -> tuple[Document, ...]:
    docs: dict[str, Document] = {}
    paths: set[str] = set()
    budget = MAX_TOTAL_BYTES
    for line, text in enumerate(index.splitlines(), 1):
        try:
            doc, size = _parse_document(root, text, budget)
        except InputError as error:
            raise InputError(f"index.jsonl ligne {line} : {error}") from None
        except (OSError, ValueError):
            raise InputError(f"index.jsonl ligne {line} : document ou JSON illisible") from None
        if doc.id in docs or doc.path in paths:
            raise InputError(f"index.jsonl ligne {line} : identifiant ou chemin en double")
        docs[doc.id] = doc
        paths.add(doc.path)
        budget -= size
    return tuple(docs[key] for key in sorted(docs))


class FolderSource:
    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> tuple[Document, ...]:
        try:
            with _directory(self._path) as root:
                index = _read_file(root, (INDEX,), MAX_INDEX_BYTES)
                docs = _documents(root, index)
                if _read_file(root, (INDEX,), MAX_INDEX_BYTES) != index:
                    raise InputError("index modifié pendant la lecture")
                return docs
        except OSError:
            raise InputError("dossier ou index.jsonl inaccessible") from None
