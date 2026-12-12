"""Adaptateurs des sources : dossier surveillé et boîte IMAP.

Dossier : les fichiers ordinaires à la racine sont relevés (ni sous-dossiers, ni fichiers
cachés, ni liens symboliques) ; un fichier classé est déplacé dans `traites/`, `refuses/`
ou `ignores/` ; un fichier en attente reste en place.

IMAP : les messages non lus sont lus sans les marquer (`BODY.PEEK`) ; chaque pièce
jointe devient un fichier. À la fermeture, un message est marqué lu si aucune de ses
pièces jointes n'est en attente ni restée sans issue ; un message dont une pièce a été
refusée reçoit aussi le mot-clé `intendant-refuse`.
"""

from __future__ import annotations

import contextlib
import email
import email.policy
import imaplib
import os
import re
import ssl
import stat
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any

from intendant.documents.application.ports import Settlement, SourceReader
from intendant.documents.domain.ingestion import IncomingFile, SourceConfig, SourceKind
from intendant.documents.infrastructure.microsoft_intake import MicrosoftFiles
from intendant.documents.infrastructure.remote_sources import DriveFiles, SftpFiles

FOLDERS: Mapping[str, str] = {"traite": "traites", "refuse": "refuses", "ignore": "ignores"}
REFUSED_KEYWORD = "intendant-refuse"
_SIZE = re.compile(rb"RFC822\.SIZE (\d+)")


_DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


class FolderSource:
    """Le dossier est fixé à l'ouverture par un descripteur, obtenu élément par élément
    sans suivre de lien ; liste, lecture et classement se font relativement à lui. Remplacer
    un élément du chemin, ou un sous-dossier de classement, par un lien pendant la relève
    ne mène donc pas ailleurs."""

    def __init__(self, name: str, root: Path, max_bytes: int) -> None:
        self._name = name
        self._max_bytes = max_bytes
        try:
            self._fd = _open_directory(root)
        except OSError as error:
            raise FileNotFoundError(f"dossier de la source {name} introuvable") from error

    def read(self) -> Iterator[IncomingFile]:
        for name in sorted(os.listdir(self._fd)):
            if name.startswith("."):
                continue
            loaded = self._load(name)
            if loaded is not None:
                content, size = loaded
                yield IncomingFile(self._name, name, name, content, size)

    def _load(self, name: str) -> tuple[bytes, int] | None:
        """Une seule ouverture, sans suivre de lien ; taille et contenu lus sur le même
        descripteur, au plus `max_bytes + 1` octets : un fichier remplacé ou qui grossit
        entre-temps ne contourne ni la borne ni le refus des liens."""
        try:
            descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self._fd)
        except OSError:  # lien symbolique, fichier disparu ou illisible
            return None
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):  # dossier, tube, périphérique
            os.close(descriptor)
            return None
        with os.fdopen(descriptor, "rb") as file:
            content = file.read(self._max_bytes + 1)
        if len(content) > self._max_bytes:
            return b"", max(info.st_size, len(content))
        return content, len(content)

    def settle(self, file: IncomingFile, outcome: Settlement) -> None:
        if outcome == "attente":
            return
        folder = FOLDERS[outcome]
        with contextlib.suppress(FileExistsError):
            os.mkdir(folder, 0o700, dir_fd=self._fd)
        try:
            target = os.open(folder, _DIRECTORY, dir_fd=self._fd)
        except OSError as error:  # un lien symbolique, par exemple
            raise PermissionError(f"source {self._name} : dossier {folder} refusé") from error
        try:
            stem, suffix = Path(file.reference).stem, Path(file.reference).suffix
            destination, counter = file.reference, 1
            while _exists(destination, target):  # deux factures du même nom : on garde les deux
                destination = f"{stem}-{counter}{suffix}"
                counter += 1
            os.rename(file.reference, destination, src_dir_fd=self._fd, dst_dir_fd=target)
        finally:
            os.close(target)

    def close(self) -> None:
        os.close(self._fd)


def _open_directory(path: Path) -> int:
    """Descripteur du dossier, chaque élément du chemin ouvert sans suivre de lien."""
    descriptor = os.open("/", _DIRECTORY)
    try:
        for part in path.absolute().parts[1:]:
            child = os.open(part, _DIRECTORY, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
    except OSError:
        os.close(descriptor)
        raise
    return descriptor


def _exists(name: str, directory: int) -> bool:
    try:
        os.stat(name, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return False
    return True


class ImapSource:
    def __init__(self, name: str, settings: Mapping[str, Any], max_bytes: int) -> None:
        self._name = name
        self._max_bytes = max_bytes
        self._mailbox = str(settings.get("mailbox", "INBOX"))
        try:
            self._client = _connect(settings)
        except OSError as error:
            raise ConnectionError(f"boîte {name} : serveur injoignable") from error
        try:
            self._client.login(str(settings["user"]), _reveal(settings["password"]))
            self._check(self._client.select(self._mailbox))
        except imaplib.IMAP4.error as error:
            self._client.logout()
            raise ConnectionRefusedError(f"boîte {name} : connexion refusée") from error
        self._expected: dict[str, int] = {}
        self._outcomes: dict[str, list[Settlement]] = {}

    def read(self) -> Iterator[IncomingFile]:
        status, data = self._client.uid("SEARCH", "UNSEEN")
        self._check((status, data))
        for uid in (data[0] or b"").decode().split():
            files = self._attachments(uid)
            self._expected[uid], self._outcomes[uid] = len(files), []
            yield from files

    def settle(self, file: IncomingFile, outcome: Settlement) -> None:
        self._outcomes[file.reference.split("/", 1)[0]].append(outcome)

    def close(self) -> None:
        try:
            for uid, outcomes in self._outcomes.items():
                if "attente" in outcomes or len(outcomes) < self._expected[uid]:
                    continue  # une pièce reste à prendre : le message reste non lu
                self._client.uid("STORE", uid, "+FLAGS", "(\\Seen)")
                if "refuse" in outcomes:
                    self._client.uid("STORE", uid, "+FLAGS", f"({REFUSED_KEYWORD})")
        finally:
            self._client.logout()

    def _attachments(self, uid: str) -> list[IncomingFile]:
        reference = uid
        size = self._size(uid)
        if size > self._max_bytes * 2:  # message trop gros pour contenir une pièce admissible
            return [IncomingFile(self._name, f"{reference}/0", "message", b"", size)]
        status, data = self._client.uid("FETCH", uid, "(BODY.PEEK[])")
        self._check((status, data))
        raw = next(part[1] for part in data if isinstance(part, tuple))
        message = email.message_from_bytes(raw, policy=email.policy.default)
        sender = str(message.get("From", ""))
        return [
            IncomingFile(
                self._name,
                f"{reference}/{index}",
                part.get_filename() or "piece",
                payload,
                sender=sender,
            )
            for index, part in enumerate(message.iter_attachments(), start=1)
            if isinstance(payload := part.get_payload(decode=True), bytes)
        ]

    def _size(self, uid: str) -> int:
        status, data = self._client.uid("FETCH", uid, "(RFC822.SIZE)")
        self._check((status, data))
        found = _SIZE.search(data[0] if isinstance(data[0], bytes) else b"")
        return int(found[1]) if found else 0

    def _check(self, response: tuple[str, Any]) -> None:
        if response[0] != "OK":
            raise ConnectionError(f"boîte {self._name} : réponse {response[0]}")


def _connect(settings: Mapping[str, Any]) -> imaplib.IMAP4:
    host, tls = str(settings["host"]), str(settings.get("tls", "implicite"))
    context = ssl.create_default_context()
    if tls == "implicite":
        return imaplib.IMAP4_SSL(
            host, int(settings.get("port", 993)), ssl_context=context, timeout=30
        )
    client = imaplib.IMAP4(host, int(settings.get("port", 143)), timeout=30)
    if tls == "starttls":
        client.starttls(context)
    return client


def _reveal(secret: object) -> str:
    """Valeur d'un secret résolu (`SecretValue`) ou d'un texte ; jamais journalisée."""
    reveal = getattr(secret, "reveal", None)
    return str(reveal() if callable(reveal) else secret)


_REMOTE_READERS: dict[SourceKind, Callable[[str, Mapping[str, Any], int], SourceReader]] = {
    SourceKind.DRIVE: DriveFiles,
    SourceKind.SHAREPOINT: MicrosoftFiles,
    SourceKind.ONEDRIVE: MicrosoftFiles,
    SourceKind.SFTP: SftpFiles,
}


class PackSourceReaders:
    """Ouvre la source déclarée. Un dossier relatif l'est par rapport au pack, sans en
    sortir ni traverser de lien symbolique ; un dossier absolu ne vient que du groupe."""

    def __init__(self, pack_dir: Path) -> None:
        self._pack_dir = pack_dir.resolve()

    def open(self, org_unit: str, source: SourceConfig, max_bytes: int) -> SourceReader:  # noqa: ARG002 (port)
        if source.kind is SourceKind.IMAP:
            return ImapSource(source.name, source.settings, max_bytes)
        if reader := _REMOTE_READERS.get(source.kind):
            return reader(source.name, source.settings, max_bytes)
        declared = Path(str(source.settings["path"]))
        folder = (self._pack_dir / declared).resolve()
        if not declared.is_absolute():
            # La règle des sources vérifie le chemin écrit : il doit être le chemin lu.
            # Un lien symbolique dans le pack mènerait sinon au dossier d'une autre UO.
            written = Path(os.path.normpath(self._pack_dir / declared))
            if not folder.is_relative_to(self._pack_dir):
                raise PermissionError(f"dossier de la source {source.name} hors du pack")
            if folder != written:
                raise PermissionError(
                    f"dossier de la source {source.name} : lien symbolique refusé"
                )
        return FolderSource(source.name, folder, max_bytes)
