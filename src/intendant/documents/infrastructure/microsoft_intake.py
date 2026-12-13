"""Relève de fichiers depuis une bibliothèque Microsoft Graph préparée pour une UO."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator, Mapping
from http import HTTPStatus
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener
from uuid import UUID

from intendant.documents.application.ports import Settlement
from intendant.documents.domain.ingestion import IncomingFile
from intendant.documents.infrastructure.remote_sources import _bounded_file, _NoRedirect

_GRAPH = "https://graph.microsoft.com"
_ID = re.compile(r"[A-Za-z0-9!_-]{1,256}")
_DOWNLOAD_HOSTS = (".sharepoint.com", ".sharepointonline.com", ".1drv.com", ".onedrive.com")
_METADATA_BYTES = 2 * 1024 * 1024
_MAX_PAGES = 20
_TIMEOUT = 15


def _identifier(value: object) -> str:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError("Identifiant Microsoft Graph invalide.")
    return value


class MicrosoftFiles:
    def __init__(self, source: str, settings: Mapping[str, Any], max_bytes: int) -> None:
        self.source, self.limit = source, max_bytes
        self._opener = build_opener(_NoRedirect())
        try:
            self.tenant = UUID(settings["locataire"])
            self.application = UUID(settings["application"])
            self.secret_file = Path(settings["secret_fichier"])
            drive = _identifier(settings["bibliotheque"])
            folder = _identifier(settings["dossier"])
        except (ValueError, KeyError, TypeError, AttributeError):
            raise OSError("Profil Microsoft Graph invalide.") from None
        self.drive = f"{_GRAPH}/v1.0/drives/{drive}/items/"
        self.children = f"{self.drive}{folder}/children"

    def _authorize(self) -> str:
        with self.secret_file.open() as file:
            secret = file.read(4096).strip()
        params = {
            "client_id": str(self.application),
            "client_secret": secret,
            "scope": f"{_GRAPH}/.default",
            "grant_type": "client_credentials",
        }
        request = Request(
            f"https://login.microsoftonline.com/{self.tenant}/oauth2/v2.0/token",
            data=urlencode(params).encode(),
        )
        with self._opener.open(request, timeout=_TIMEOUT) as response:
            result = json.loads(response.read(_METADATA_BYTES + 1))
        return str(result["access_token"])

    def read(self) -> Iterator[IncomingFile]:
        try:
            token = self._authorize()
            url = (
                self.children
                + "?"
                + urlencode({"$select": "id,name,size,file,remoteItem", "$top": "100"})
            )
            for _ in range(_MAX_PAGES):
                result = self._list(url, token)
                for item in result["value"]:
                    if "file" in item and "remoteItem" not in item:
                        yield self._file(item, token)
                next_page = result.get("@odata.nextLink")
                if not next_page:
                    return
                if urlsplit(next_page)._replace(query="", fragment="").geturl() != self.children:
                    raise ValueError("Pagination Microsoft Graph inattendue.")  # noqa: TRY301
                url = next_page
        except (OSError, ValueError, KeyError, TypeError):
            raise OSError("Lecture de la bibliothèque Microsoft impossible.") from None
        raise OSError("Inventaire de la bibliothèque Microsoft trop volumineux.")

    def _list(self, url: str, token: str) -> dict[str, Any]:
        request = Request(url, headers={"Authorization": f"Bearer {token}"})  # noqa: S310 (URL Graph vérifiée)
        with self._opener.open(request, timeout=_TIMEOUT) as response:
            return dict(json.loads(response.read(_METADATA_BYTES + 1)))

    def _file(self, item: Mapping[str, Any], token: str) -> IncomingFile:
        identifier = _identifier(item["id"])
        name, size = str(item["name"]), int(item.get("size", 0))
        if size > self.limit:
            return IncomingFile(self.source, identifier, name, b"", size)
        request = Request(  # noqa: S310 (URL Graph fixe et identifiants validés)
            f"{self.drive}{identifier}/content", headers={"Authorization": f"Bearer {token}"}
        )
        try:
            with self._opener.open(request, timeout=_TIMEOUT) as response:
                content = response.read(self.limit + 1)
        except HTTPError as redirect:
            if redirect.code != HTTPStatus.FOUND:
                raise
            with redirect:
                target = redirect.headers.get("Location", "")
            content = self._download(target)
        return _bounded_file(self.source, identifier, name, content, self.limit)

    def _download(self, target: str) -> bytes:
        destination = urlsplit(target)
        if (
            destination.scheme != "https"
            or destination.port not in (None, 443)
            or destination.username is not None
            or not (destination.hostname or "").endswith(_DOWNLOAD_HOSTS)
        ):
            raise OSError("Hôte de téléchargement Microsoft inattendu.")
        # L'URL préauthentifiée ne reçoit jamais le jeton Microsoft Graph.
        with self._opener.open(Request(target), timeout=_TIMEOUT) as response:  # noqa: S310 (HTTPS et domaine Microsoft vérifiés)
            return bytes(response.read(self.limit + 1))

    def settle(self, file: IncomingFile, outcome: Settlement) -> None:
        """La bibliothèque distante reste en lecture seule."""

    def close(self) -> None:
        """Les réponses HTTP sont fermées pendant leur lecture."""
