"""Lecture d'un jeu généré pour l'injection : on relit exactement ce que le générateur a écrit."""

from __future__ import annotations

from pathlib import Path

import pytest

from intendant.demo.application.inject import DatasetNotFoundError
from intendant.demo.domain.defect_rates import CATALOG
from intendant.demo.domain.generator import generate
from intendant.demo.domain.injection import entity_loads
from intendant.demo.domain.profiles import profile
from intendant.demo.infrastructure.dataset_reader import JsonFilesDatasetReader
from intendant.demo.infrastructure.files import JsonFilesDatasetWriter

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("profile_name", ["eti-standard", "petite-pme"])
def test_reading_a_written_dataset_gives_the_loads_of_the_generated_one(
    tmp_path: Path, profile_name: str
) -> None:
    dataset = generate(profile(profile_name), 42, CATALOG)
    JsonFilesDatasetWriter().write(dataset, (), tmp_path)

    assert JsonFilesDatasetReader().read(tmp_path) == entity_loads(dataset)


def test_a_folder_without_manifest_is_not_a_generated_dataset(tmp_path: Path) -> None:
    (tmp_path / "autre.txt").write_text("x", encoding="utf-8")

    with pytest.raises(DatasetNotFoundError, match="intendant demo generate"):
        JsonFilesDatasetReader().read(tmp_path)


def test_a_missing_folder_is_reported(tmp_path: Path) -> None:
    with pytest.raises(DatasetNotFoundError):
        JsonFilesDatasetReader().read(tmp_path / "absent")
