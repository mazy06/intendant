"""Suites de contrat des ports de l'annuaire : `DirectorySource` (export SCIM) et
`DirectoryRepository` (instantané). Le faux et l'adaptateur réel passent chaque suite."""

from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path

import pytest

from intendant.organisation.application.errors import PackUnreadableError
from intendant.organisation.application.ports import DirectoryRepository
from intendant.organisation.domain.directory import (
    Directory,
    DirectoryImportError,
    Member,
)
from intendant.organisation.domain.org_unit import OrgUnitPath
from intendant.organisation.infrastructure.directory import (
    JsonDirectoryRepository,
    ScimExportReader,
)
from tests.fakes.pack import InMemoryDirectoryRepository

pytestmark = pytest.mark.contract

DEMO_EXPORT = Path(__file__).resolve().parents[2] / "packs" / "exemple-groupe" / "annuaire-demo"
LIST = "urn:ietf:params:scim:api:messages:2.0:ListResponse"

FR = OrgUnitPath("fr")
FR_SERVICES = OrgUnitPath("fr/services")
DIRECTORY = Directory(
    (FR, FR_SERVICES),
    (Member("u1", "alice@exemple.test", (FR_SERVICES,), FR_SERVICES),),
)


# Suite DirectorySource


def _write_export(folder: Path, users: list[object], groups: list[object]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name, resources in (("Users.json", users), ("Groups.json", groups)):
        document = {"schemas": [LIST], "totalResults": len(resources), "Resources": resources}
        (folder / name).write_text(json.dumps(document), encoding="utf-8")
    return folder


def test_demo_export_is_read_keeping_only_what_the_directory_needs() -> None:
    export = ScimExportReader(DEMO_EXPORT).read()

    assert len(export.users) == 6
    assert [u.active for u in export.users].count(False) == 1
    alice = next(u for u in export.users if u.id == "u-001")
    assert alice.user_name == "alice.martin@exemple-industries.test"
    services = next(g for g in export.groups if g.display_name == "GRP-FR-SERVICES")
    assert services.user_ids == ("u-001", "u-002")
    admin = next(u for u in export.users if u.user_name == "admin@intendant.test")
    assert admin.active
    assert {g.display_name for g in export.groups if admin.id in g.user_ids} == {
        "GRP-ADMIN-LOCAL-FR",
        "GRP-ADMIN-LOCAL-DE",
    }


def test_active_defaults_to_true_and_group_members_are_counted(tmp_path: Path) -> None:
    folder = _write_export(
        tmp_path / "export",
        [{"id": "u1", "userName": "a@x.test"}],
        [
            {
                "id": "g1",
                "displayName": "G",
                "members": [{"value": "u1"}, {"value": "g2", "type": "Group"}],
            },
            {"id": "g2", "displayName": "H"},
        ],
    )

    export = ScimExportReader(folder).read()

    assert export.users[0].active is True
    assert export.groups[0].user_ids == ("u1",)
    assert export.groups[0].nested_groups == 1
    assert export.groups[1].user_ids == ()


def test_missing_file_is_an_import_error(tmp_path: Path) -> None:
    with pytest.raises(DirectoryImportError, match=re.escape("Users.json : fichier introuvable")):
        ScimExportReader(tmp_path).read()


@pytest.mark.parametrize(
    ("users", "expected"),
    [
        ([{"userName": "a@x.test"}], "Users.json : ressource 1, « id » texte attendu"),
        ([{"id": "u1", "userName": ""}], "Users.json : ressource 1, « userName » texte attendu"),
        (
            [{"id": "u1", "userName": "a", "active": "oui"}],
            "Users.json : ressource 1, « active » booléen attendu",
        ),
        (["texte"], "Users.json : ressource 1, objet attendu"),
    ],
)
def test_malformed_users_are_reported_by_position(
    tmp_path: Path, users: list[object], expected: str
) -> None:
    folder = _write_export(tmp_path / "export", users, [])

    with pytest.raises(DirectoryImportError) as raised:
        ScimExportReader(folder).read()

    assert expected in raised.value.problems


def test_error_messages_never_copy_personal_values(tmp_path: Path) -> None:
    folder = _write_export(tmp_path / "export", [{"id": 7, "userName": "secret.person@x.test"}], [])

    with pytest.raises(DirectoryImportError) as raised:
        ScimExportReader(folder).read()

    assert "secret.person" not in str(raised.value)


def test_not_a_list_response_is_rejected(tmp_path: Path) -> None:
    folder = _write_export(tmp_path / "export", [], [])
    (folder / "Groups.json").write_text('{"Resources": {}}', encoding="utf-8")

    with pytest.raises(
        DirectoryImportError, match=re.escape("Groups.json : ListResponse SCIM attendu")
    ):
        ScimExportReader(folder).read()


def test_invalid_json_is_rejected(tmp_path: Path) -> None:
    folder = _write_export(tmp_path / "export", [], [])
    (folder / "Users.json").write_text("{", encoding="utf-8")

    with pytest.raises(DirectoryImportError, match=re.escape("Users.json : JSON invalide")):
        ScimExportReader(folder).read()


def test_oversized_file_is_rejected_before_parsing(tmp_path: Path) -> None:
    folder = _write_export(tmp_path / "export", [], [])

    with pytest.raises(
        DirectoryImportError, match=re.escape("Users.json : fichier trop volumineux")
    ):
        ScimExportReader(folder, max_bytes=10).read()


# Suite DirectoryRepository


@pytest.fixture(params=["memoire", "json"])
def repository(request: pytest.FixtureRequest, tmp_path: Path) -> DirectoryRepository:
    if request.param == "memoire":
        return InMemoryDirectoryRepository()
    return JsonDirectoryRepository(tmp_path / "pack" / ".intendant" / "annuaire.json")


def test_nothing_imported_yet(repository: DirectoryRepository) -> None:
    assert repository.load() is None


def test_saved_directory_is_loaded_back_unchanged(repository: DirectoryRepository) -> None:
    repository.save(DIRECTORY)

    assert repository.load() == DIRECTORY


def test_last_save_wins(repository: DirectoryRepository) -> None:
    repository.save(DIRECTORY)
    smaller = Directory((FR,), ())
    repository.save(smaller)

    assert repository.load() == smaller


# Propres à l'instantané JSON


def test_snapshot_is_private_and_ignored_by_git(tmp_path: Path) -> None:
    snapshot = tmp_path / ".intendant" / "annuaire.json"
    JsonDirectoryRepository(snapshot).save(DIRECTORY)

    assert stat.S_IMODE(snapshot.stat().st_mode) == 0o600
    assert (snapshot.parent / ".gitignore").read_text(encoding="utf-8") == "*\n"


def test_same_directory_gives_the_same_bytes(tmp_path: Path) -> None:
    snapshot = tmp_path / "annuaire.json"
    repository = JsonDirectoryRepository(snapshot)
    repository.save(DIRECTORY)
    first = snapshot.read_bytes()
    repository.save(DIRECTORY)

    assert snapshot.read_bytes() == first


def test_failed_write_keeps_the_previous_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    snapshot = tmp_path / "annuaire.json"
    repository = JsonDirectoryRepository(snapshot)
    repository.save(DIRECTORY)
    before = snapshot.read_bytes()

    def fail(*_: object) -> None:
        raise OSError("disque plein")

    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(OSError, match=re.escape("disque plein")):
        repository.save(Directory((FR,), ()))

    assert snapshot.read_bytes() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == [".gitignore", "annuaire.json"]


def test_corrupted_snapshot_asks_for_a_new_import(tmp_path: Path) -> None:
    snapshot = tmp_path / "annuaire.json"
    snapshot.write_text('{"version": 1, "org_units": "x"}', encoding="utf-8")

    with pytest.raises(
        PackUnreadableError, match=re.escape("relancer `intendant directory import`")
    ):
        JsonDirectoryRepository(snapshot).load()
