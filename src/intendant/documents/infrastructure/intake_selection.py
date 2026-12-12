"""Sélection de la source de dépôt par UO et profils distants provisionnés sur le serveur."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import stat
from collections.abc import Iterator, Mapping
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path
from typing import Any

from intendant.documents.application.intake import (
    INTAKE_SOURCE,
    BrowsableIntake,
    IntakeChoice,
    IntakeFolder,
    IntakeFolders,
    IntakeProfile,
)
from intendant.documents.domain.ingestion import SourceConfig, SourceKind
from intendant.documents.infrastructure.intake_paths import child_folder, folder_parts
from intendant.documents.infrastructure.remote_sources import SftpFiles
from intendant.documents.infrastructure.sources import _open_directory

_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}")
_MAX_FOLDERS = 500


@dataclass(frozen=True, slots=True)
class IntakeSelection:
    database: Path
    profiles_path: str = field(repr=False)
    pack_directory: Path | None = None

    def profiles(self, unit: str) -> list[IntakeProfile]:
        return [
            IntakeProfile(
                profile["id"],
                profile["nom"],
                profile["type"],
                profile["connexion"].get("dossier") if profile["type"] == "sftp" else None,
            )
            for profile in self._profiles(unit).values()
        ]

    def read(self, unit: str) -> IntakeChoice | None:
        if not self.database.exists():
            return None
        with self._connection() as db:
            row = db.execute(
                "SELECT kind, target, folder FROM source_selection WHERE uo = ?", (unit,)
            ).fetchone()
        return IntakeChoice(*row) if row else None

    def choose(self, unit: str, choice: IntakeChoice) -> None:
        self._source(unit, choice)
        with self._connection() as db, db:
            db.execute(
                "INSERT INTO source_selection (uo, kind, target, folder) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(uo) DO UPDATE SET kind = excluded.kind, target = excluded.target, "
                "folder = excluded.folder",
                (unit, choice.type, choice.cible, choice.dossier),
            )

    def selected_source(self, unit: str) -> SourceConfig | None:
        choice = self.read(unit)
        return self._source(unit, choice) if choice else None

    def _source(self, unit: str, choice: IntakeChoice) -> SourceConfig:
        if choice.type == "dossier":
            if choice.dossier is not None:
                raise ValueError("Le dossier local se sélectionne dans le dépôt de son unité.")
            folder_parts(choice.cible)
            return SourceConfig(
                INTAKE_SOURCE, SourceKind.FOLDER, {"path": str(_local_path(unit, choice.cible))}
            )
        profile = self._profiles(unit).get(choice.cible)
        if profile is None or profile["type"] != choice.type:
            raise ValueError("Connexion indisponible pour cette unité.")
        settings = profile["connexion"]
        if choice.dossier:
            if choice.type != "sftp":
                raise ValueError("Cette connexion utilise le dossier préparé pour son profil.")
            folder_parts(choice.dossier)
            settings = {**settings, "sous_dossier": choice.dossier}
        return SourceConfig(INTAKE_SOURCE, SourceKind(choice.type), settings)

    def browse(
        self, unit: str, kind: BrowsableIntake, profile_id: str, folder: str
    ) -> IntakeFolders:
        folder_parts(folder)
        if kind == "dossier":
            names = self._local_folders(unit, folder)
            display = str(_local_path(unit, folder))
        else:
            config = self._source(unit, IntakeChoice(kind, profile_id))
            display = str(config.settings["dossier"]).rstrip("/")
            display = f"{display}/{folder}" if folder else display or "/"
            source = SftpFiles(INTAKE_SOURCE, config.settings, 1)
            try:
                names = list(islice(source.folders(folder), _MAX_FOLDERS + 1))
            finally:
                source.close()
        if len(names) > _MAX_FOLDERS:
            raise OSError("Ce dossier contient trop de sous-dossiers.")
        folders = [
            IntakeFolder(name, relative)
            for name in sorted(names, key=str.casefold)
            if (relative := child_folder(folder, name)) is not None
        ]
        return IntakeFolders(display, folder, folders)

    def _local_folders(self, unit: str, folder: str) -> list[str]:
        relative = Path("depot") / unit / "imports" / folder
        path = (self.pack_directory or self.database.parent.parent) / relative
        try:
            descriptor = _open_directory(path)
        except FileNotFoundError:
            if not folder:
                return []
            raise
        try:
            return [name for name in os.listdir(descriptor) if _directory_at(descriptor, name)]
        finally:
            os.close(descriptor)

    def _profiles(self, unit: str) -> dict[str, dict[str, Any]]:
        if not self.profiles_path:
            return {}
        try:
            records = json.loads(Path(self.profiles_path).read_text(encoding="utf-8"))
            return _unit_profiles(records, unit)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            raise OSError("Profils de synchronisation indisponibles.") from None

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        try:
            with closing(self._connect()) as db:
                yield db
        except sqlite3.Error:
            raise OSError("Sélection de la source indisponible.") from None

    def _connect(self) -> sqlite3.Connection:
        self.database.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        os.close(os.open(self.database, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600))
        connection = sqlite3.connect(self.database, timeout=10)
        try:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS source_selection "
                "(uo TEXT PRIMARY KEY, kind TEXT NOT NULL, target TEXT NOT NULL, folder TEXT)"
            )
            if not _has_folder_column(connection):
                with connection:
                    connection.execute("BEGIN IMMEDIATE")
                    if not _has_folder_column(connection):
                        connection.execute("ALTER TABLE source_selection ADD COLUMN folder TEXT")

        except sqlite3.Error:
            connection.close()
            raise
        return connection


def _unit_profiles(records: object, unit: str) -> dict[str, dict[str, Any]]:
    if not isinstance(records, list):
        raise TypeError("Liste de profils attendue.")
    result: dict[str, dict[str, Any]] = {}
    for profile in records:
        if profile["uo"] != unit:
            continue
        identifier, label, kind = profile["id"], profile["nom"], profile["type"]
        if (
            not _ID.fullmatch(identifier)
            or identifier in result
            or not label.strip()
            or kind not in ("google-drive", "sharepoint", "onedrive", "sftp")
            or not isinstance(profile["connexion"], Mapping)
        ):
            raise ValueError("Profil de connexion invalide.")
        result[identifier] = profile
    return result


def _has_folder_column(db: sqlite3.Connection) -> bool:
    return any(row[1] == "folder" for row in db.execute("PRAGMA table_info(source_selection)"))


def _local_path(unit: str, folder: str) -> Path:
    root = Path("depot") / unit
    return root / "imports" / folder if folder else root


def _directory_at(parent: int, name: str) -> bool:
    try:
        return stat.S_ISDIR(os.stat(name, dir_fd=parent, follow_symlinks=False).st_mode)
    except FileNotFoundError:
        return False
