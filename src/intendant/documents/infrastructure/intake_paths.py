"""Chemins relatifs utilisés par les sélecteurs de dossier."""

from pathlib import PurePosixPath

_RESERVED = {"traites", "refuses", "ignores"}
_MAX_LENGTH = 180
_FIRST_PRINTABLE = 32


def folder_parts(value: str) -> tuple[str, ...]:
    if not value:
        return ()
    parts = tuple(value.split("/"))
    if (
        len(value) > _MAX_LENGTH
        or "\\" in value
        or any(ord(char) < _FIRST_PRINTABLE for char in value)
        or any(
            not part or part != part.strip() or part.startswith(".") or part in _RESERVED
            for part in parts
        )
    ):
        raise ValueError("Le dossier doit rester dans la racine autorisée.")
    return parts


def child_folder(parent: str, name: str) -> str | None:
    if not name or name.startswith(".") or "/" in name:
        return None
    relative = str(PurePosixPath(parent) / name)
    try:
        folder_parts(relative)
    except ValueError:
        return None
    return relative
