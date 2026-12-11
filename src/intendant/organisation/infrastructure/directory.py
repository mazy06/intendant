"""Adaptateurs de l'annuaire : lecteur d'export SCIM 2.0 et instantané JSON atomique.

Couche anti-corruption : seuls `id`, `userName`, `active` et les appartenances sont lus ;
le reste de l'export (noms, courriels, téléphones) n'entre jamais dans le domaine. Les
messages d'erreur donnent la position d'une ressource, jamais une valeur personnelle.
"""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path

from intendant.organisation.application.errors import PackUnreadableError
from intendant.organisation.domain.directory import (
    Directory,
    DirectoryExport,
    DirectoryGroup,
    DirectoryImportError,
    DirectoryUser,
    Member,
)
from intendant.organisation.domain.org_unit import InvalidOrgUnitPathError, OrgUnitPath

USERS_FILE = "Users.json"
GROUPS_FILE = "Groups.json"
MAX_EXPORT_BYTES = 50 * 1024 * 1024
SNAPSHOT_VERSION = 1


class ScimExportReader:
    """Lit `Users.json` et `Groups.json` (réponses `ListResponse` SCIM 2.0) d'un dossier."""

    def __init__(self, export_dir: Path, *, max_bytes: int = MAX_EXPORT_BYTES) -> None:
        self._export_dir = export_dir
        self._max_bytes = max_bytes

    def read(self) -> DirectoryExport:
        problems: list[str] = []
        users = [
            user
            for index, resource in enumerate(self._resources(USERS_FILE), 1)
            if (user := _user(index, resource, problems)) is not None
        ]
        groups = [
            group
            for index, resource in enumerate(self._resources(GROUPS_FILE), 1)
            if (group := _group(index, resource, problems)) is not None
        ]
        if problems:
            raise DirectoryImportError(problems)
        return DirectoryExport(tuple(users), tuple(groups))

    def _resources(self, name: str) -> list[object]:
        path = self._export_dir / name
        try:
            size = path.stat().st_size
        except FileNotFoundError:
            raise DirectoryImportError([f"{name} : fichier introuvable"]) from None
        if size > self._max_bytes:
            raise DirectoryImportError([f"{name} : fichier trop volumineux"])
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:  # JSON invalide ou encodage non UTF-8
            raise DirectoryImportError([f"{name} : JSON invalide"]) from None
        resources = document.get("Resources", []) if isinstance(document, Mapping) else None
        if not isinstance(resources, list):
            raise DirectoryImportError([f"{name} : ListResponse SCIM attendu"])
        return resources


def _user(index: int, resource: object, problems: list[str]) -> DirectoryUser | None:
    where = f"{USERS_FILE} : ressource {index}"
    if not isinstance(resource, Mapping):
        problems.append(f"{where}, objet attendu")
        return None
    uid, name, active = resource.get("id"), resource.get("userName"), resource.get("active", True)
    found = [
        *([] if _text(uid) else [f"{where}, « id » texte attendu"]),
        *([] if _text(name) else [f"{where}, « userName » texte attendu"]),
        *([] if isinstance(active, bool) else [f"{where}, « active » booléen attendu"]),
    ]
    problems.extend(found)
    if found:
        return None
    return DirectoryUser(str(uid), str(name), bool(active))


def _group(index: int, resource: object, problems: list[str]) -> DirectoryGroup | None:
    where = f"{GROUPS_FILE} : ressource {index}"
    if not isinstance(resource, Mapping):
        problems.append(f"{where}, objet attendu")
        return None
    gid, name, members = (
        resource.get("id"),
        resource.get("displayName"),
        resource.get("members", []),
    )
    found = [
        *([] if _text(gid) else [f"{where}, « id » texte attendu"]),
        *([] if _text(name) else [f"{where}, « displayName » texte attendu"]),
        *([] if isinstance(members, list) else [f"{where}, « members » liste attendue"]),
    ]
    if not found and not all(isinstance(m, Mapping) and _text(m.get("value")) for m in members):
        found.append(f"{where}, chaque membre doit avoir une « value » texte")
    problems.extend(found)
    if found:
        return None
    users = tuple(str(m["value"]) for m in members if m.get("type", "User") == "User")
    return DirectoryGroup(str(gid), str(name), users, len(members) - len(users))


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value)


class JsonDirectoryRepository:
    """Instantané JSON, octets identiques pour un même annuaire, remplacé d'un bloc.

    Son dossier reçoit un `.gitignore` (`*`) : même placé dans un pack versionné,
    l'annuaire et ses données personnelles ne sont jamais commités.
    """

    def __init__(self, snapshot: Path) -> None:
        self._snapshot = snapshot

    def load(self) -> Directory | None:
        try:
            document = json.loads(self._snapshot.read_text(encoding="utf-8"))
            return _directory_from(document)
        except FileNotFoundError:
            return None
        except (ValueError, KeyError, TypeError, InvalidOrgUnitPathError):
            raise PackUnreadableError(
                f"{self._snapshot.name} : instantané d'annuaire illisible, "
                "relancer `intendant directory import`"
            ) from None

    def save(self, directory: Directory) -> None:
        folder = self._snapshot.parent
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        ignore = folder / ".gitignore"
        if not ignore.exists():
            ignore.write_text("*\n", encoding="utf-8")
        payload = json.dumps(_directory_to(directory), ensure_ascii=False, indent=2, sort_keys=True)
        descriptor, temporary = tempfile.mkstemp(dir=folder, prefix=".annuaire-", suffix=".tmp")
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write(payload + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(temporary, 0o600)
            os.replace(temporary, self._snapshot)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise


def _directory_to(directory: Directory) -> dict[str, object]:
    return {
        "version": SNAPSHOT_VERSION,
        "org_units": [unit.value for unit in directory.org_units],
        "members": [
            {
                "id": member.user_id,
                "userName": member.user_name,
                "org_units": [unit.value for unit in member.org_units],
                "home": member.home.value,
            }
            for member in directory.members
        ],
    }


def _directory_from(document: Mapping[str, object]) -> Directory:
    if document["version"] != SNAPSHOT_VERSION:
        raise ValueError("version d'instantané inconnue")
    units = _strings(document["org_units"])
    members = document["members"]
    if not isinstance(members, list):
        raise TypeError("members")
    return Directory(
        tuple(OrgUnitPath(u) for u in units),
        tuple(
            Member(
                str(m["id"]),
                str(m["userName"]),
                tuple(OrgUnitPath(u) for u in _strings(m["org_units"])),
                OrgUnitPath(str(m["home"])),
            )
            for m in members
        ),
    )


def _strings(value: object) -> Sequence[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise TypeError("liste de textes attendue")
    return value
