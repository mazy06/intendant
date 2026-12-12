import json
from pathlib import Path

import pytest

from intendant.connaissances.infrastructure.drive import DriveConfig, DriveSource
from intendant.connaissances.infrastructure.folder import FolderSource

pytestmark = pytest.mark.contract


@pytest.mark.parametrize("connector", ["folder", "drive"])
def test_sources_report_content_and_current_rights(connector: str, tmp_path: Path) -> None:
    permissions = [{"type": "group", "emailAddress": "fr@example.test", "role": "reader"}]
    if connector == "folder":
        (tmp_path / "guide.md").write_text("Procédure d'accueil")
        source = FolderSource(tmp_path)
    else:

        def fetch(route: str, params: dict[str, str]) -> bytes:
            if route == "files":
                return json.dumps({"files": [{"id": "guide", "name": "Guide"}]}).encode()
            if route.endswith("/permissions"):
                return json.dumps({"permissions": permissions}).encode()
            assert route == "files/guide/export", params
            return "Procédure d'accueil".encode()

        source = DriveSource(
            DriveConfig(
                "folder123", "fr", "fr", "service@example.test", {"fr@example.test": "GRP-FR"}
            ),
            fetch,
        )
    for allowed in (True, False):
        if connector == "folder":
            (tmp_path / "index.jsonl").write_text(
                json.dumps(
                    {
                        "id": "guide",
                        "fichier": "guide.md",
                        "titre": "Guide",
                        "langue": "fr",
                        "uo": "fr",
                        "groupes_lecteurs": ["GRP-FR"] if allowed else [],
                    }
                )
            )
        elif not allowed:
            permissions.clear()
        [document] = source.read()
        assert (document.id, document.unit, document.language) == ("guide", "fr", "fr")
        if allowed:
            assert document.text == "Procédure d'accueil"
            assert document.groups == ("GRP-FR",)
        else:
            assert document.groups == ()


def test_drive_flags_public_documents_without_exporting_text() -> None:
    def fetch(route: str, _params: dict[str, str]) -> bytes:
        if route == "files":
            return b'{"files":[{"id":"guide","name":"Guide"}]}'
        assert route == "files/guide/permissions"
        return b'{"permissions":[{"type":"anyone","role":"reader"}]}'

    source = DriveSource(DriveConfig("root", "fr", "fr", "service@example.test", {}), fetch)
    [document] = source.read()
    assert document.permission_problem == "acl_drive_non_rapprochee"
    assert not document.text
