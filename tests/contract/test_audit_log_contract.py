"""Suite de contrat du port `AuditLog` : faux en mémoire et journal JSON Lines."""

from __future__ import annotations

import stat
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest

from intendant.socle.audit.domain.journal import verify_chain
from intendant.socle.audit.infrastructure.jsonl_log import JsonlAuditLog, SystemClock
from intendant.socle.audit.public import (
    GENESIS_HASH,
    AuditEntry,
    AuditLog,
    AuditLogError,
    CorruptRecord,
)
from tests.fakes.audit import InMemoryAuditLog

pytestmark = pytest.mark.contract

AT = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
ENTRY = AuditEntry("local:conformite", "exemple-france", "socle", "directory.import", "accepte")


@pytest.fixture(params=["memoire", "jsonl"])
def log(request: pytest.FixtureRequest, tmp_path: Path) -> AuditLog:
    if request.param == "memoire":
        return InMemoryAuditLog()
    return JsonlAuditLog(tmp_path / ".intendant" / "audit.jsonl")


def test_appended_events_are_chained_and_read_back_in_order(log: AuditLog) -> None:
    first = log.append(ENTRY, AT)
    second = log.append(ENTRY, AT)

    assert first.previous_hash == GENESIS_HASH
    assert second.previous_hash == first.hash
    assert list(log.records()) == [first, second]


def test_new_log_has_no_records(log: AuditLog) -> None:
    assert list(log.records()) == []


def test_written_chain_verifies(log: AuditLog) -> None:
    for _ in range(5):
        log.append(ENTRY, AT)

    report = verify_chain(log.records())

    assert report.intact
    assert report.count == 5


# Journal JSON Lines


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "pack" / ".intendant" / "audit.jsonl"


def test_file_is_private_and_excluded_from_git(path: Path) -> None:
    JsonlAuditLog(path).append(ENTRY, AT)

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert (path.parent / ".gitignore").read_text(encoding="utf-8") == "*\n"


def test_existing_events_are_never_rewritten(path: Path) -> None:
    log = JsonlAuditLog(path)
    log.append(ENTRY, AT)
    before = path.read_bytes()

    log.append(ENTRY, AT)

    assert path.read_bytes().startswith(before)


def test_a_new_instance_continues_the_chain(path: Path) -> None:
    first = JsonlAuditLog(path).append(ENTRY, AT)

    second = JsonlAuditLog(path).append(ENTRY, AT)

    assert (second.sequence, second.previous_hash) == (2, first.hash)


def test_concurrent_appends_keep_a_single_chain(path: Path) -> None:
    """Quatre écrivains, chacun avec sa propre ouverture du fichier : le verrou les sérialise."""
    writers = [threading.Thread(target=_append_many, args=(path, 25)) for _ in range(4)]
    for writer in writers:
        writer.start()
    for writer in writers:
        writer.join()

    report = verify_chain(JsonlAuditLog(path).records())

    assert report.intact, report.problems
    assert report.count == 100


def _append_many(path: Path, count: int) -> None:
    log = JsonlAuditLog(path)
    for _ in range(count):
        log.append(ENTRY, AT)


@pytest.mark.parametrize(
    ("damage", "reason"),
    [
        (lambda text: text + "{pas du json\n", "JSON invalide"),
        (lambda text: text + '{"sequence": 3}\n', "événement hors format"),
        (lambda text: text + '{"sequence": 3', "ligne incomplète"),
    ],
)
def test_unreadable_line_is_reported_without_its_content(
    path: Path, damage: Callable[[str], str], reason: str
) -> None:
    log = JsonlAuditLog(path)
    log.append(ENTRY, AT)
    log.append(ENTRY, AT)
    path.write_text(damage(path.read_text(encoding="utf-8")), encoding="utf-8")

    records = list(log.records())

    last = records[-1]
    assert isinstance(last, CorruptRecord)
    assert last.line == 3
    assert reason in last.reason


def test_append_refuses_to_write_after_an_unreadable_last_line(path: Path) -> None:
    log = JsonlAuditLog(path)
    log.append(ENTRY, AT)
    with path.open("a", encoding="utf-8") as stream:
        stream.write('{"interrompu": ')

    with pytest.raises(AuditLogError, match="audit verify"):
        log.append(ENTRY, AT)


def test_last_line_longer_than_a_read_chunk_is_found(path: Path) -> None:
    long_entry = AuditEntry(
        "local:" + "a" * 120,
        "exemple-france",
        "socle",
        "directory.import",
        "accepte",
        tuple((f"compteur_{i:03d}", i) for i in range(300)),
    )
    log = JsonlAuditLog(path)
    log.append(long_entry, AT)
    log.append(long_entry, AT)

    assert verify_chain(log.records()).intact


def test_unwritable_location_raises_audit_log_error(tmp_path: Path) -> None:
    blocker = tmp_path / "fichier"
    blocker.write_text("", encoding="utf-8")
    log = JsonlAuditLog(blocker / "audit.jsonl")

    with pytest.raises(AuditLogError, match="non inscriptible"):
        log.append(ENTRY, AT)


def test_system_clock_is_utc() -> None:
    assert SystemClock().now().utcoffset() is not None
    assert SystemClock().now().tzinfo == UTC


def test_symlinked_log_is_refused_and_its_target_untouched(path: Path, tmp_path: Path) -> None:
    target = tmp_path / "ailleurs.txt"
    target.write_text("contenu\n", encoding="utf-8")
    path.parent.mkdir(parents=True)
    path.symlink_to(target)

    with pytest.raises(AuditLogError, match="non inscriptible"):
        JsonlAuditLog(path).append(ENTRY, AT)

    assert target.read_text(encoding="utf-8") == "contenu\n"


def test_symlinked_folder_is_refused(path: Path, tmp_path: Path) -> None:
    elsewhere = tmp_path / "ailleurs"
    elsewhere.mkdir()
    path.parent.parent.mkdir(parents=True)
    path.parent.symlink_to(elsewhere)

    with pytest.raises(AuditLogError, match="lien symbolique"):
        JsonlAuditLog(path).append(ENTRY, AT)

    assert list(elsewhere.iterdir()) == []


def test_too_open_existing_log_is_restricted(path: Path) -> None:
    log = JsonlAuditLog(path)
    log.append(ENTRY, AT)
    path.chmod(0o644)

    log.append(ENTRY, AT)

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
