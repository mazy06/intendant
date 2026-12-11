"""Adaptateurs de l'ingestion : dossier, comptage des pages, stockage, registre et boîte IMAP.

Disque et SQLite toujours ; Redis, S3 (MinIO) et IMAP (GreenMail) si leurs variables
`INTENDANT_TEST_*` sont définies (CI, ou profil compose `documents`).
"""

from __future__ import annotations

import imaplib
import io
import os
import smtplib
import stat
import threading
import uuid
from collections.abc import Callable, Iterator
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import pytest
import redis
from minio import Minio
from reportlab.pdfgen.canvas import Canvas

from intendant.documents.application.ingestion import ProcessIngestionJob
from intendant.documents.application.ports import IngestionLedger
from intendant.documents.domain.ingestion import (
    IncomingFile,
    IngestionJob,
    SourceConfig,
    SourceKind,
)
from intendant.documents.infrastructure.ledger import RedisIngestionLedger, SqliteIngestionLedger
from intendant.documents.infrastructure.pages import PdfiumPageCounter
from intendant.documents.infrastructure.runtime import ArqIngestionQueue, arq_worker
from intendant.documents.infrastructure.sources import (
    REFUSED_KEYWORD,
    FolderSource,
    ImapSource,
    PackSourceReaders,
)
from intendant.documents.infrastructure.storage import FileSystemDocumentStore, S3DocumentStore
from tests.fakes.ingestion import RecordingAudit

pytestmark = pytest.mark.contract

REDIS_URL = os.environ.get("INTENDANT_TEST_REDIS_URL")
S3 = {
    name: os.environ.get(f"INTENDANT_TEST_S3_{name}")
    for name in ("ENDPOINT", "ACCESS_KEY", "SECRET_KEY")
}
IMAP = {
    name: os.environ.get(f"INTENDANT_TEST_IMAP_{name}") for name in ("HOST", "PORT", "SMTP_PORT")
}
redis_only = pytest.mark.skipif(not REDIS_URL, reason="INTENDANT_TEST_REDIS_URL absent")
s3_only = pytest.mark.skipif(not all(S3.values()), reason="INTENDANT_TEST_S3_* absents")
imap_only = pytest.mark.skipif(not all(IMAP.values()), reason="INTENDANT_TEST_IMAP_* absents")
UO = "exemple-france/bu-services"


def _pdf(pages: int) -> bytes:
    buffer = io.BytesIO()
    canvas = Canvas(buffer)
    for page in range(pages):
        canvas.drawString(72, 720, f"Facture, page {page + 1}")
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


# Comptage des pages


def test_pages_of_a_pdf_are_counted_without_rendering() -> None:
    assert PdfiumPageCounter().pages(_pdf(3)) == 3


def test_an_unreadable_pdf_has_no_page_count() -> None:
    assert PdfiumPageCounter().pages(b"%PDF-1.7\n tronque") is None


# Dossier surveillé


def test_folder_reads_regular_files_only(tmp_path: Path) -> None:
    (tmp_path / "b.pdf").write_bytes(b"B")
    (tmp_path / "a.pdf").write_bytes(b"A")
    (tmp_path / ".cache").write_bytes(b"cache")
    (tmp_path / "sous-dossier").mkdir()
    (tmp_path / "lien.pdf").symlink_to(tmp_path / "a.pdf")

    files = list(FolderSource("depot", tmp_path, 1000).read())

    assert [(f.reference, f.content) for f in files] == [("a.pdf", b"A"), ("b.pdf", b"B")]
    assert {f.source for f in files} == {"depot"}


def test_folder_does_not_load_an_oversized_file(tmp_path: Path) -> None:
    (tmp_path / "enorme.pdf").write_bytes(b"x" * 101)

    [file] = FolderSource("depot", tmp_path, 100).read()

    assert (file.content, file.declared_size) == (b"", 101)


def test_folder_skips_special_files_without_blocking(tmp_path: Path) -> None:
    os.mkfifo(tmp_path / "tube.pdf")
    (tmp_path / "a.pdf").write_bytes(b"A")

    assert [f.reference for f in FolderSource("depot", tmp_path, 1000).read()] == ["a.pdf"]


def test_folder_moves_settled_files_and_leaves_waiting_ones(tmp_path: Path) -> None:
    for name in ("ok.pdf", "ko.exe", "logo.png", "plus-tard.pdf"):
        (tmp_path / name).write_bytes(name.encode())
    source = FolderSource("depot", tmp_path, 1000)
    files = {f.reference: f for f in source.read()}

    source.settle(files["ok.pdf"], "traite")
    source.settle(files["ko.exe"], "refuse")
    source.settle(files["logo.png"], "ignore")
    source.settle(files["plus-tard.pdf"], "attente")

    assert (tmp_path / "traites" / "ok.pdf").exists()
    assert (tmp_path / "refuses" / "ko.exe").exists()
    assert (tmp_path / "ignores" / "logo.png").exists()
    assert [f.reference for f in source.read()] == ["plus-tard.pdf"]


def test_a_settlement_folder_replaced_by_a_symlink_is_not_followed(tmp_path: Path) -> None:
    root, elsewhere = tmp_path / "depot", tmp_path / "autre-uo"
    root.mkdir()
    elsewhere.mkdir()
    (root / "traites").symlink_to(elsewhere)
    (root / "a.pdf").write_bytes(b"A")
    source = FolderSource("depot", root, 1000)
    [file] = source.read()

    with pytest.raises(PermissionError, match="dossier traites refusé"):
        source.settle(file, "traite")

    assert list(elsewhere.iterdir()) == []
    assert (root / "a.pdf").exists()


def test_folder_keeps_both_files_of_the_same_name(tmp_path: Path) -> None:
    source = FolderSource("depot", tmp_path, 1000)
    for content in (b"1", b"2"):
        (tmp_path / "facture.pdf").write_bytes(content)
        [file] = source.read()
        source.settle(file, "traite")

    assert sorted(p.name for p in (tmp_path / "traites").iterdir()) == [
        "facture-1.pdf",
        "facture.pdf",
    ]


def test_a_missing_folder_is_an_unreachable_source(tmp_path: Path) -> None:
    with pytest.raises(OSError, match="depot"):
        FolderSource("depot", tmp_path / "absent", 1000)


def test_a_relative_folder_cannot_leave_the_pack(tmp_path: Path) -> None:
    (tmp_path / "pack").mkdir()
    (tmp_path / "ailleurs").mkdir()
    readers = PackSourceReaders(tmp_path / "pack")

    with pytest.raises(PermissionError, match="hors du pack"):
        readers.open(UO, SourceConfig("depot", SourceKind.FOLDER, {"path": "../ailleurs"}), 1000)


def test_a_relative_folder_cannot_go_through_a_symlink(tmp_path: Path) -> None:
    other = tmp_path / "depot" / "exemple-deutschland"
    other.mkdir(parents=True)
    (tmp_path / "depot" / "exemple-france").mkdir()
    (tmp_path / "depot" / "exemple-france" / "lien").symlink_to(other)
    source = SourceConfig("depot", SourceKind.FOLDER, {"path": "depot/exemple-france/lien"})

    with pytest.raises(PermissionError, match="lien symbolique"):
        PackSourceReaders(tmp_path).open(UO, source, 1000)


def test_a_relative_folder_is_read_from_the_pack(tmp_path: Path) -> None:
    (tmp_path / "depot").mkdir()
    (tmp_path / "depot" / "a.pdf").write_bytes(b"A")
    source = PackSourceReaders(tmp_path).open(
        UO, SourceConfig("depot", SourceKind.FOLDER, {"path": "depot"}), 1000
    )

    assert [f.reference for f in source.read()] == ["a.pdf"]


# Stockage


def test_disk_store_writes_private_files_under_the_unit(tmp_path: Path) -> None:
    FileSystemDocumentStore(tmp_path).put(f"{UO}/abc", b"contenu", "application/pdf")

    path = tmp_path / UO / "abc"
    assert path.read_bytes() == b"contenu"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_disk_store_reads_back_and_reports_a_missing_key(tmp_path: Path) -> None:
    store = FileSystemDocumentStore(tmp_path)
    store.put(f"{UO}/abc", b"contenu", "application/pdf")

    assert store.get(f"{UO}/abc") == b"contenu"
    with pytest.raises(KeyError):
        store.get(f"{UO}/absent")


def test_disk_store_does_not_follow_a_link(tmp_path: Path) -> None:
    (tmp_path / UO).mkdir(parents=True)
    (tmp_path / "secret").write_bytes(b"secret")
    (tmp_path / UO / "lien").symlink_to(tmp_path / "secret")

    with pytest.raises(OSError):  # noqa: PT011 (ELOOP, propre au système)
        FileSystemDocumentStore(tmp_path).get(f"{UO}/lien")


@s3_only
def test_s3_store_puts_the_object_under_its_unit_prefix() -> None:
    endpoint = str(S3["ENDPOINT"])
    client = Minio(
        endpoint.split("://", 1)[-1],
        access_key=S3["ACCESS_KEY"],
        secret_key=S3["SECRET_KEY"],
        secure=endpoint.startswith("https://"),
    )
    bucket = f"intendant-test-{uuid.uuid4().hex[:8]}"
    client.make_bucket(bucket)
    try:
        store = S3DocumentStore(client, bucket)
        store.put(f"{UO}/abc", b"contenu", "application/pdf")
        assert store.get(f"{UO}/abc") == b"contenu"
        with pytest.raises(KeyError):
            store.get(f"{UO}/absent")
        response = client.get_object(bucket, f"{UO}/abc")
        assert response.read() == b"contenu"
        assert response.headers["Content-Type"] == "application/pdf"
        client.remove_object(bucket, f"{UO}/abc")
    finally:
        client.remove_bucket(bucket)


@s3_only
def test_s3_store_reports_a_missing_bucket_as_unavailable() -> None:
    endpoint = str(S3["ENDPOINT"])
    client = Minio(
        endpoint.split("://", 1)[-1],
        access_key=S3["ACCESS_KEY"],
        secret_key=S3["SECRET_KEY"],
        secure=endpoint.startswith("https://"),
    )
    with pytest.raises(OSError, match="NoSuchBucket"):
        S3DocumentStore(client, "absent-" + uuid.uuid4().hex[:8]).put("k", b"x", "application/pdf")


# Registre des empreintes et des quotas


@pytest.fixture(params=["sqlite", pytest.param("redis", marks=redis_only)])
def open_ledger(
    request: pytest.FixtureRequest, tmp_path: Path
) -> Iterator[Callable[[], IngestionLedger]]:
    """Ouvre une nouvelle connexion au même registre (une « autre relève »)."""
    if request.param == "redis":
        prefix = f"intendant-test:{uuid.uuid4().hex}"
        clients: list[Any] = []

        def open_redis() -> IngestionLedger:
            client = redis.Redis.from_url(str(REDIS_URL))
            clients.append(client)
            return RedisIngestionLedger(client, prefix)

        yield open_redis
        for key in clients[0].scan_iter(f"{prefix}:*"):
            clients[0].delete(key)
        for client in clients:
            client.close()
    else:
        yield lambda: SqliteIngestionLedger(tmp_path / "ingestion.sqlite")


def test_a_fingerprint_is_claimed_once_per_unit(open_ledger: Callable[[], IngestionLedger]) -> None:
    first, second = open_ledger(), open_ledger()

    assert first.claim(UO, "abc")
    assert not second.claim(UO, "abc")
    assert second.claim("exemple-allemagne", "abc")


def test_a_released_fingerprint_can_be_claimed_again(
    open_ledger: Callable[[], IngestionLedger],
) -> None:
    ledger = open_ledger()
    ledger.claim(UO, "abc")

    ledger.release(UO, "abc")

    assert ledger.claim(UO, "abc")


def test_quotas_are_per_source_per_unit_and_per_hour(
    open_ledger: Callable[[], IngestionLedger],
) -> None:
    ledger = open_ledger()

    assert [ledger.reserve(UO, "depot", "2026121109", 2, 3) for _ in range(3)] == [
        True,
        True,
        False,
    ]
    assert ledger.reserve(UO, "boite", "2026121109", 2, 3)
    assert not ledger.reserve(UO, "boite", "2026121109", 2, 3)  # UO à 3
    assert ledger.reserve(UO, "depot", "2026121110", 2, 3)  # heure suivante
    assert ledger.reserve("exemple-allemagne", "depot", "2026121109", 2, 3)


def test_concurrent_runs_never_exceed_the_quota(open_ledger: Callable[[], IngestionLedger]) -> None:
    granted: list[bool] = []
    lock = threading.Lock()

    def run() -> None:
        ledger = open_ledger()
        for _ in range(10):
            result = ledger.reserve(UO, "depot", "2026121109", 15, 100)
            with lock:
                granted.append(result)

    threads = [threading.Thread(target=run) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert granted.count(True) == 15


# Boîte IMAP (GreenMail)


@pytest.fixture
def mailbox() -> dict[str, Any]:
    """Boîte neuve : GreenMail crée l'utilisateur à sa première connexion."""
    user = f"factures-{uuid.uuid4().hex[:8]}@exemple.test"
    return {
        "host": IMAP["HOST"],
        "port": IMAP["PORT"],
        "tls": "aucun",
        "user": user,
        "password": "x",
    }


def _deliver(settings: dict[str, Any], *attachments: tuple[str, bytes]) -> None:
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = (
        "fournisseur@exemple.test",
        settings["user"],
        "Facture",
    )
    message.set_content("Veuillez trouver notre facture.")
    for name, content in attachments:
        message.add_attachment(
            content, maintype="application", subtype="octet-stream", filename=name
        )
    with smtplib.SMTP(settings["host"], int(str(IMAP["SMTP_PORT"]))) as smtp:
        smtp.send_message(message)


def _flags(settings: dict[str, Any]) -> list[str]:
    client = imaplib.IMAP4(settings["host"], int(settings["port"]))
    client.login(settings["user"], settings["password"])
    client.select("INBOX")
    _, data = client.fetch("1:*", "(FLAGS)")
    client.logout()
    return [line.decode() for line in data if isinstance(line, bytes)]


@imap_only
def test_imap_reads_attachments_of_unread_messages(mailbox: dict[str, Any]) -> None:
    _deliver(mailbox, ("facture.pdf", b"%PDF-1"), ("logo.png", b"\x89PNG"))
    source = ImapSource("boite", mailbox, 1000)

    files = list(source.read())
    source.close()

    assert [(f.name, f.content) for f in files] == [
        ("facture.pdf", b"%PDF-1"),
        ("logo.png", b"\x89PNG"),
    ]
    assert {f.sender for f in files} == {"fournisseur@exemple.test"}
    assert "\\Seen" not in _flags(mailbox)[0]  # lu sans être marqué


@imap_only
def test_imap_marks_a_message_read_once_all_its_attachments_are_settled(
    mailbox: dict[str, Any],
) -> None:
    _deliver(mailbox, ("facture.pdf", b"%PDF-1"), ("virus.exe", b"MZ"))
    _deliver(mailbox, ("plus-tard.pdf", b"%PDF-2"))
    source = ImapSource("boite", mailbox, 1000)
    files = {f.name: f for f in source.read()}

    source.settle(files["facture.pdf"], "traite")
    source.settle(files["virus.exe"], "refuse")
    source.settle(files["plus-tard.pdf"], "attente")
    source.close()

    first, second = _flags(mailbox)
    assert "\\Seen" in first
    assert REFUSED_KEYWORD in first
    assert "\\Seen" not in second
    again = ImapSource("boite", mailbox, 1000)
    assert [f.name for f in again.read()] == ["plus-tard.pdf"]
    again.close()


@imap_only
def test_imap_does_not_download_an_oversized_message(mailbox: dict[str, Any]) -> None:
    _deliver(mailbox, ("enorme.pdf", b"%PDF-" + b"x" * 5000))
    source = ImapSource("boite", mailbox, 1000)

    [file] = source.read()
    source.close()

    assert file.content == b""
    assert file.declared_size > 1000


@imap_only
def test_an_unreachable_imap_server_is_an_unreachable_source(mailbox: dict[str, Any]) -> None:
    with pytest.raises(OSError, match="boite"):
        ImapSource("boite", {**mailbox, "port": "1"}, 1000)


def test_incoming_file_never_shows_its_content() -> None:
    assert "secret" not in repr(IncomingFile("s", "r", "n", b"secret"))


# File Arq et worker (Redis)


@redis_only
def test_arq_queue_runs_each_document_once_through_the_worker() -> None:
    started: list[tuple[str, dict[str, str]]] = []

    class Starter:
        def start(self, org_unit: str, inputs: dict[str, str]) -> str:
            started.append((org_unit, inputs))
            return f"document_recu-{len(started)}"

    digest = uuid.uuid4().hex
    job = IngestionJob(UO, "depot", digest, f"{UO}/{digest}", "application/pdf", "a@b.test")
    queue = ArqIngestionQueue(str(REDIS_URL))
    try:
        queue.enqueue(job)
        queue.enqueue(job)  # même document : sans effet
    finally:
        queue.close()

    worker = arq_worker(
        str(REDIS_URL), ProcessIngestionJob(Starter(), RecordingAudit()), burst=True
    )
    worker.run()

    assert started == [
        (
            UO,
            {
                "cle": f"{UO}/{digest}",
                "empreinte": digest,
                "source": "depot",
                "type_mime": "application/pdf",
                "expediteur": "a@b.test",
            },
        )
    ]


@redis_only
def test_an_unreachable_redis_is_an_unavailable_queue() -> None:
    with pytest.raises(OSError, match="Redis"):
        ArqIngestionQueue("redis://127.0.0.1:1")
