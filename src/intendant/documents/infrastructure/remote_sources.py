"""Sources distantes en lecture seule. La déduplication reste gérée par l'ingestion."""

from __future__ import annotations

import json
import re
import stat
from collections.abc import Iterator, Mapping
from importlib import import_module
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from intendant.documents.application.ports import Settlement
from intendant.documents.domain.ingestion import IncomingFile
from intendant.documents.infrastructure.intake_paths import folder_parts

_DRIVE_ID = re.compile(r"[a-zA-Z0-9_-]{1,128}")
_MAX_DRIVE_PAGES = 20
_TIMEOUT = 15


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args: Any, **_kwargs: Any) -> None:
        return None


class DriveFiles:
    def __init__(self, source: str, settings: Mapping[str, Any], max_bytes: int) -> None:
        self.source, self.limit = source, max_bytes
        try:
            folder = settings["dossier"]
            if not _DRIVE_ID.fullmatch(folder):
                raise ValueError("Identifiant de dossier invalide.")  # noqa: TRY301
            self.folder = folder
            oauth = import_module("google.oauth2.service_account")
            self.credentials = oauth.Credentials.from_service_account_file(
                settings["identifiants"], scopes=["https://www.googleapis.com/auth/drive.readonly"]
            )
        except (ImportError, OSError, ValueError, KeyError, TypeError):
            raise OSError("Configuration du dossier Google Drive indisponible.") from None

    def _get(self, endpoint: str, params: dict[str, str], limit: int) -> bytes:
        try:
            if not self.credentials.valid:
                transport = import_module("google.auth.transport.requests").Request()
                self.credentials.refresh(transport)
            request = Request(
                f"https://www.googleapis.com/drive/v3/{endpoint}?{urlencode(params)}",
                headers={"Authorization": f"Bearer {self.credentials.token}"},
            )
            with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT) as response:
                return bytes(response.read(limit + 1))
        except Exception as error:
            raise OSError("Lecture Google Drive impossible.") from error

    def read(self) -> Iterator[IncomingFile]:
        params = {
            "q": f"'{self.folder}' in parents and trashed = false",
            "fields": "nextPageToken,incompleteSearch,files(id,name,mimeType,size)",
            "pageSize": "100",
            "orderBy": "name",
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
        }
        try:
            for _ in range(_MAX_DRIVE_PAGES):
                result = json.loads(self._get("files", params, 1024 * 1024))
                if result.get("incompleteSearch"):
                    raise OSError("Inventaire Google Drive incomplet.")
                for item in result["files"]:
                    if not item["mimeType"].startswith("application/vnd.google-apps."):
                        yield self._file(item)
                if not (token := result.get("nextPageToken")):
                    return
                params["pageToken"] = token
        except (ValueError, KeyError, TypeError, AttributeError):
            raise OSError("Inventaire Google Drive illisible.") from None
        raise OSError("Inventaire Google Drive trop volumineux.")

    def _file(self, item: Mapping[str, Any]) -> IncomingFile:
        identifier = item["id"]
        if not _DRIVE_ID.fullmatch(identifier):
            raise OSError("Une référence Google Drive est invalide.")
        size = int(item.get("size", "0"))
        if size > self.limit:
            return IncomingFile(self.source, identifier, item["name"], b"", size)
        content = self._get(
            f"files/{identifier}", {"alt": "media", "supportsAllDrives": "true"}, self.limit
        )
        return _bounded_file(self.source, identifier, item["name"], content, self.limit)

    def settle(self, file: IncomingFile, outcome: Settlement) -> None:
        """Le dossier partenaire reste en lecture seule."""

    def close(self) -> None:
        """La réponse HTTP est fermée après chaque téléchargement."""


class SftpFiles:
    def __init__(self, source: str, settings: Mapping[str, Any], max_bytes: int) -> None:
        self.source, self.limit = source, max_bytes
        try:
            self.folder = PurePosixPath(settings["dossier"])
            if not self.folder.is_absolute() or ".." in self.folder.parts:
                raise ValueError("Chemin distant invalide.")  # noqa: TRY301
            ssh = import_module("paramiko")
            self._ssh = ssh.SSHClient()
            try:
                self._ssh.load_host_keys(settings["known_hosts"])
                self._ssh.set_missing_host_key_policy(ssh.RejectPolicy())
                self._ssh.connect(
                    settings["hote"],
                    port=int(settings.get("port", 22)),
                    username=settings["utilisateur"],
                    key_filename=settings["cle_privee"],
                    look_for_keys=False,
                    allow_agent=False,
                    timeout=_TIMEOUT,
                    banner_timeout=_TIMEOUT,
                    auth_timeout=_TIMEOUT,
                    channel_timeout=_TIMEOUT,
                )
                self._sftp = self._ssh.open_sftp()
                self._sftp.get_channel().settimeout(_TIMEOUT)
                self.folder = self._folder(str(settings.get("sous_dossier", "")))

            except Exception:
                self._ssh.close()
                raise
        except Exception:
            raise OSError("Connexion SFTP impossible ou clé du serveur non reconnue.") from None

    def _folder(self, relative: str) -> PurePosixPath:
        folder = self.folder
        for part in folder_parts(relative):
            folder /= part
            if not stat.S_ISDIR(self._sftp.lstat(str(folder)).st_mode or 0):
                raise OSError("Le dossier SFTP doit être un dossier ordinaire.")
        return folder

    def folders(self, relative: str) -> Iterator[str]:
        try:
            target = self._folder(relative)
            for entry in self._sftp.listdir_iter(str(target), read_aheads=1):
                if stat.S_ISDIR(entry.st_mode or 0):
                    yield entry.filename
        except (ValueError, OSError):
            raise
        except Exception:
            raise OSError("Impossible de lire les dossiers SFTP.") from None

    def read(self) -> Iterator[IncomingFile]:
        try:
            for entry in self._sftp.listdir_iter(str(self.folder), read_aheads=1):
                name = entry.filename
                if name.startswith(".") or "/" in name or not stat.S_ISREG(entry.st_mode or 0):
                    continue
                path = str(self.folder / name)
                with self._sftp.open(path, "rb") as file:
                    content = bytes(file.read(self.limit + 1))
                yield _bounded_file(self.source, name, name, content, self.limit)
        except Exception:
            raise OSError("Lecture SFTP impossible.") from None

    def settle(self, file: IncomingFile, outcome: Settlement) -> None:
        """Le dossier partenaire reste en lecture seule."""

    def close(self) -> None:
        self._ssh.close()


def _bounded_file(
    source: str, identifier: str, name: str, content: bytes, limit: int
) -> IncomingFile:
    return IncomingFile(
        source, identifier, name, content if len(content) <= limit else b"", len(content)
    )
