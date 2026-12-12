import json
from collections.abc import Callable
from pathlib import Path

import pytest

from intendant.connaissances.application.results import InputError
from intendant.connaissances.infrastructure.folder import MAX_FILE_BYTES, FolderSource

pytestmark = pytest.mark.contract


def _index(root: Path, name: str) -> None:
    (root / "index.jsonl").write_text(
        json.dumps(
            {
                "id": "fiche",
                "fichier": name,
                "titre": "Fiche",
                "langue": "fr",
                "uo": "fr",
                "groupes_lecteurs": ["BU-FR"],
            }
        )
        + "\n"
    )


def test_folder_reads_declared_markdown_only(tmp_path: Path) -> None:
    file = tmp_path / "guide.md"
    file.write_text("# Guide\n\nUne source.\n")
    (tmp_path / "autre.md").write_text("Sans ACL")
    _index(tmp_path, "connaissances/guide.md")
    [doc] = FolderSource(tmp_path).read()
    assert doc.text == file.read_text()
    assert doc.groups == ("BU-FR",)


@pytest.mark.parametrize("name", ["../guide.md", "/guide.md", "connaissances/fr/../guide.md"])
def test_folder_rejects_paths_outside_root(tmp_path: Path, name: str) -> None:
    _index(tmp_path, name)
    with pytest.raises(InputError, match="chemin hors du dossier"):
        FolderSource(tmp_path).read()


@pytest.mark.parametrize("is_directory", [False, True])
def test_folder_rejects_symlink_components(tmp_path: Path, is_directory: bool) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    original = outside / "secret.md"
    original.write_text("Secret fictif.")
    root = tmp_path / "connaissances"
    root.mkdir()
    if is_directory:
        (root / "lien").symlink_to(outside, target_is_directory=True)
        name = "lien/secret.md"
    else:
        (root / "lien.md").symlink_to(original)
        name = "lien.md"
    _index(root, name)
    with pytest.raises(InputError, match="document ou JSON illisible"):
        FolderSource(root).read()


def test_folder_rejects_a_duplicate_scope_key(tmp_path: Path) -> None:
    _index(tmp_path, "guide.md")
    index = tmp_path / "index.jsonl"
    index.write_text(index.read_text().replace('"uo": "fr"', '"uo": "fr", "uo": null'))
    with pytest.raises(InputError, match="clé JSON dupliquée"):
        FolderSource(tmp_path).read()


@pytest.mark.parametrize(
    "change",
    [
        lambda row: row.pop("uo"),
        lambda row: row.update({"groupes_lecteurs": None}),
        lambda row: row.update({"id": "invalide/chemin"}),
        lambda row: row.update({"titre": ""}),
        lambda row: row.update({"fichier": "guide.pdf"}),
    ],
)
def test_folder_rejects_an_invalid_manifest_row(
    tmp_path: Path, change: Callable[[dict[str, object]], object]
) -> None:
    _index(tmp_path, "guide.md")
    index = tmp_path / "index.jsonl"
    row = json.loads(index.read_text())
    change(row)
    index.write_text(json.dumps(row) + "\n")
    with pytest.raises(InputError, match=r"index\.jsonl ligne 1"):
        FolderSource(tmp_path).read()


def test_folder_rejects_an_unavailable_index(tmp_path: Path) -> None:
    with pytest.raises(InputError, match="inaccessible"):
        FolderSource(tmp_path).read()


def test_folder_rejects_an_oversized_document(tmp_path: Path) -> None:
    _index(tmp_path, "guide.md")
    with (tmp_path / "guide.md").open("wb") as file:
        file.truncate(MAX_FILE_BYTES + 1)
    with pytest.raises(InputError, match="trop volumineux"):
        FolderSource(tmp_path).read()


def test_folder_rejects_duplicate_document_ids(tmp_path: Path) -> None:
    (tmp_path / "guide.md").write_text("corpus")
    _index(tmp_path, "guide.md")
    index = tmp_path / "index.jsonl"
    index.write_text(index.read_text() * 2)
    with pytest.raises(InputError, match="ligne 2 : identifiant ou chemin en double"):
        FolderSource(tmp_path).read()
