"""Fichiers privés du profil, conservés dans le volume d'état du pack."""

import os
import tempfile
from pathlib import Path


class ProfileFiles:
    def __init__(self, directory: Path, extension: str) -> None:
        self._directory = directory
        self._extension = extension

    def read(self, subject: str) -> bytes | None:
        try:
            return (self._directory / f"{subject}.{self._extension}").read_bytes()
        except FileNotFoundError:
            return None

    def write(self, subject: str, data: bytes) -> None:
        self._directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(dir=self._directory)
        temporary = Path(name)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
            temporary.replace(self._directory / f"{subject}.{self._extension}")
        finally:
            temporary.unlink(missing_ok=True)
