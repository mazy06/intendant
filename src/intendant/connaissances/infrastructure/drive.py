"""Connecteur Google Drive en lecture seule, limité aux Google Docs d'un dossier."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from intendant.connaissances.application.results import InputError
from intendant.connaissances.domain.catalog import Document
from intendant.connaissances.infrastructure.folder import MAX_FILE_BYTES, MAX_TOTAL_BYTES

_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
_MAX_PAGES = 20
_MAX_FILES = 400
Fetch = Callable[[str, dict[str, str]], bytes]


@dataclass(frozen=True)
class DriveConfig:
    folder: str
    unit: str | None
    language: str
    service_account: str
    groups: Mapping[str, str]

    @classmethod
    def load(cls, marker: Path) -> DriveConfig:
        try:
            data = json.loads(marker.read_text(encoding="utf-8"))
            account, folder = data["compte_service"], data["dossier"]
            unit, language = data["uo"], data["langue"]
            groups = data["groupes"]
        except (OSError, ValueError, TypeError, KeyError):
            raise InputError("configuration Drive illisible") from None
        return _validated(folder, unit, language, account, groups)


def _validated(
    folder: object, unit: object, language: object, account: object, groups: object
) -> DriveConfig:
    if (
        not isinstance(folder, str)
        or not _ID.fullmatch(folder)
        or not isinstance(language, str)
        or language not in ("fr", "de")
        or (unit is not None and (not isinstance(unit, str) or not unit))
        or not isinstance(account, str)
        or not account
        or not isinstance(groups, dict)
        or not all(
            isinstance(email, str) and email and isinstance(group, str) and group
            for email, group in groups.items()
        )
    ):
        raise InputError("configuration Drive illisible")
    return DriveConfig(
        folder,
        unit,
        language,
        account.casefold(),
        {email.casefold(): group for email, group in groups.items()},
    )


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args: Any, **_kwargs: Any) -> None:
        return None


@dataclass(frozen=True)
class GoogleDriveHttp:
    token: Callable[[], str]

    def __call__(self, path: str, params: dict[str, str]) -> bytes:
        url = f"https://www.googleapis.com/drive/v3/{path}?{urlencode(params)}"
        try:
            request = Request(
                url, headers={"Authorization": f"Bearer {self.token()}"}, method="GET"
            )
            with build_opener(_NoRedirect()).open(request, timeout=15) as response:
                data = response.read(MAX_FILE_BYTES + 1)
        except (URLError, OSError, ValueError):
            raise InputError("lecture Drive impossible") from None
        if len(data) > MAX_FILE_BYTES:
            raise InputError("réponse Drive trop volumineuse")
        return bytes(data)


@dataclass(frozen=True)
class DriveSource:
    config: DriveConfig
    fetch: Fetch

    def read(self) -> tuple[Document, ...]:
        files = self._pages(
            "files",
            "files",
            {
                "q": f"'{self.config.folder}' in parents and trashed = false "
                "and mimeType = 'application/vnd.google-apps.document'",
                "fields": "nextPageToken,incompleteSearch,files(id,name)",
                "pageSize": "100",
                "supportsAllDrives": "true",
                "includeItemsFromAllDrives": "true",
            },
        )
        docs: dict[str, Document] = {}
        budget = MAX_TOTAL_BYTES
        for item in files:
            doc = self._document(item)
            budget -= len(doc.text.encode())
            if budget < 0 or len(docs) >= _MAX_FILES or doc.id in docs:
                raise InputError("inventaire Drive trop volumineux ou incohérent")
            docs[doc.id] = doc
        return tuple(docs[key] for key in sorted(docs))

    def _document(self, item: dict[str, Any]) -> Document:
        key, title = item.get("id"), item.get("name")
        if not isinstance(key, str) or not _ID.fullmatch(key) or not isinstance(title, str):
            raise InputError("métadonnées Drive invalides")
        permissions = self._pages(
            f"files/{key}/permissions",
            "permissions",
            {
                "fields": (
                    "nextPageToken,permissions(type,emailAddress,role,deleted,expirationTime)"
                ),
                "pageSize": "100",
                "supportsAllDrives": "true",
            },
        )
        groups = self._groups(permissions)
        try:
            text = (
                self.fetch(f"files/{key}/export", {"mimeType": "text/plain"}).decode()
                if groups
                else ""
            )
        except UnicodeDecodeError:
            raise InputError("document Drive exporté illisible") from None
        return Document(
            key,
            f"drive/{key}",
            title,
            self.config.language,
            self.config.unit,
            groups or (),
            text,
            permission_problem="acl_drive_non_rapprochee" if groups is None else None,
        )

    def _groups(self, permissions: Iterator[dict[str, Any]]) -> tuple[str, ...] | None:
        groups: set[str] = set()
        for row in permissions:
            if row.get("deleted") is True or _expired(row.get("expirationTime")):
                continue
            email = str(row.get("emailAddress", "")).casefold()
            if row.get("type") == "user" and email == self.config.service_account:
                continue
            group = self.config.groups.get(email)
            if (
                row.get("type") != "group"
                or not group
                or row.get("role")
                not in {
                    "reader",
                    "commenter",
                    "writer",
                    "fileOrganizer",
                    "organizer",
                    "owner",
                }
            ):
                return None
            groups.add(group)
        return tuple(sorted(groups))

    def _pages(self, path: str, field: str, params: dict[str, str]) -> Iterator[dict[str, Any]]:
        seen: set[str] = set()
        for _ in range(_MAX_PAGES):
            try:
                payload = json.loads(self.fetch(path, params))
            except ValueError:
                raise InputError("réponse Drive invalide") from None
            if not isinstance(payload, dict) or payload.get("incompleteSearch"):
                raise InputError("inventaire Drive incomplet")
            items = payload.get(field, [])
            if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
                raise InputError("inventaire Drive invalide")
            yield from items
            token = payload.get("nextPageToken")
            if token is None:
                return
            if not isinstance(token, str) or token in seen:
                raise InputError("pagination Drive invalide")
            seen.add(token)
            params = {**params, "pageToken": token}
        raise InputError("inventaire Drive trop volumineux")


def _expired(value: object) -> bool:
    if value is None:
        return False
    try:
        if isinstance(value, str):
            return datetime.fromisoformat(value) <= datetime.now(UTC)
    except (ValueError, TypeError):
        pass
    raise InputError("expiration Drive invalide")
