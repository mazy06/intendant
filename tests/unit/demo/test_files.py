"""Écriture du jeu généré : jamais dans un dossier étranger, régénération possible."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from morphic.demo.infrastructure.files import MANIFEST, JsonFilesDatasetWriter
from morphic.demo.infrastructure.rendering import PdfDocumentRenderer
from morphic.demo.public import GenerateDemoGroup, OutputNotOwnedError, UnknownProfileError

pytestmark = pytest.mark.unit


def _generator() -> GenerateDemoGroup:
    return GenerateDemoGroup(JsonFilesDatasetWriter(), PdfDocumentRenderer())


def test_report_gives_the_volumes(tmp_path: Path) -> None:
    report = _generator().execute("petite-pme", 3, tmp_path / "sortie")

    assert (report.profile, report.seed, report.users) == ("petite-pme", 3, 40)
    manifest = json.loads((tmp_path / "sortie" / MANIFEST).read_text(encoding="utf-8"))
    assert manifest["volumes"]["salaries"] == 40


def test_a_previous_generation_can_be_regenerated(tmp_path: Path) -> None:
    _generator().execute("petite-pme", 1, tmp_path)
    _generator().execute("petite-pme", 2, tmp_path)

    manifest = json.loads((tmp_path / MANIFEST).read_text(encoding="utf-8"))
    assert manifest["graine"] == 2


def test_regenerating_with_another_seed_leaves_no_stale_document(tmp_path: Path) -> None:
    _generator().execute("petite-pme", 1, tmp_path)
    (tmp_path / "documents" / "notes-a-garder.txt").write_text("x", encoding="utf-8")
    _generator().execute("petite-pme", 2, tmp_path)

    manifest = json.loads((tmp_path / MANIFEST).read_text(encoding="utf-8"))
    on_disk = {str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*") if p.is_file()}
    assert on_disk == {*manifest["fichiers"], MANIFEST, "documents/notes-a-garder.txt"}


def test_a_tampered_manifest_cannot_remove_files_outside_the_folder(tmp_path: Path) -> None:
    outside = tmp_path / "a-proteger.txt"
    outside.write_text("x", encoding="utf-8")
    out = tmp_path / "sortie"
    _generator().execute("petite-pme", 1, out)
    manifest = json.loads((out / MANIFEST).read_text(encoding="utf-8"))
    manifest["fichiers"].append("../a-proteger.txt")
    (out / MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")

    _generator().execute("petite-pme", 1, out)

    assert outside.is_file()


def test_report_counts_the_purchase_documents(tmp_path: Path) -> None:
    report = _generator().execute("petite-pme", 1, tmp_path)

    lines = (tmp_path / "verite-terrain" / "documents.jsonl").read_text(encoding="utf-8")
    assert report.documents == len(lines.splitlines()) >= 40


def test_an_empty_existing_folder_is_accepted(tmp_path: Path) -> None:
    _generator().execute("petite-pme", 1, tmp_path)

    assert (tmp_path / "annuaire" / "Users.json").is_file()


def test_a_foreign_folder_is_left_untouched(tmp_path: Path) -> None:
    (tmp_path / "rapport.docx").write_bytes(b"x")

    with pytest.raises(OutputNotOwnedError):
        _generator().execute("petite-pme", 1, tmp_path)
    assert [p.name for p in tmp_path.iterdir()] == ["rapport.docx"]


def test_unknown_profile_writes_nothing(tmp_path: Path) -> None:
    with pytest.raises(UnknownProfileError):
        _generator().execute("geant", 1, tmp_path / "sortie")
    assert not (tmp_path / "sortie").exists()
