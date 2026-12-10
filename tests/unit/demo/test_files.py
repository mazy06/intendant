"""Écriture du jeu généré : jamais dans un dossier étranger, régénération possible."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from morphic.demo.infrastructure.files import MANIFEST, JsonFilesDatasetWriter
from morphic.demo.public import GenerateDemoGroup, OutputNotOwnedError, UnknownProfileError

pytestmark = pytest.mark.unit


def _generator() -> GenerateDemoGroup:
    return GenerateDemoGroup(JsonFilesDatasetWriter())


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
