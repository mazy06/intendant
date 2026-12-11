"""CLI `documents` : codes de sortie et messages (catalogue simulé)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from intendant.documents.application.catalog import DocumentTypeCatalog
from intendant.documents.entrypoints.cli import build_documents_cli
from tests.unit.documents.test_catalog_use_cases import FRAIS, FakeFieldsChecker, FakeSource

pytestmark = pytest.mark.unit

runner = CliRunner()


def _cli(**types: Any) -> Any:
    return build_documents_cli(
        lambda _: DocumentTypeCatalog(FakeSource(types), FakeFieldsChecker())
    )


def _document(tmp_path: Path, content: str) -> str:
    path = tmp_path / "document.json"
    path.write_text(content, encoding="utf-8")
    return str(path)


def test_types_lists_each_type_with_its_circuit() -> None:
    frais = FRAIS | {"approval": [{"up_to": 500, "roles": ["manager"]}, {"roles": ["daf"]}]}

    result = runner.invoke(_cli(frais=frais), ["types", "pack", "--ou", "exemple-france"])

    assert result.exit_code == 0
    assert "frais : Note de frais    ← pack.yaml" in result.output
    assert "circuit : jusqu'à 500 : manager ; au-delà : daf" in result.output
    assert "1 type(s) de document pour exemple-france" in result.output


def test_a_single_tier_applies_to_every_amount() -> None:
    result = runner.invoke(_cli(frais=FRAIS), ["types", "pack"])

    assert "circuit : tous montants : manager_bu" in result.output
    assert "1 type(s) de document pour le groupe" in result.output


def test_invalid_types_exit_with_1_and_list_the_problems() -> None:
    result = runner.invoke(_cli(frais=FRAIS | {"approval": []}), ["types", "pack"])

    assert result.exit_code == 1
    assert "- frais.approval : au moins un palier est attendu" in result.output


def test_a_conforming_document_exits_with_0(tmp_path: Path) -> None:
    document = _document(tmp_path, json.dumps({"montant_ttc": "12.00"}))

    result = runner.invoke(_cli(frais=FRAIS), ["check", "pack", document, "--type", "frais"])

    assert result.exit_code == 0
    assert "Document conforme au type frais" in result.output


def test_a_non_conforming_document_exits_with_1(tmp_path: Path) -> None:
    result = runner.invoke(
        _cli(frais=FRAIS), ["check", "pack", _document(tmp_path, "{}"), "--type", "frais"]
    )

    assert result.exit_code == 1
    assert "- montant_ttc : champ obligatoire manquant" in result.output


@pytest.mark.parametrize(
    ("content", "message"),
    [("pas du json", "illisible (JSONDecodeError)"), ("[1, 2]", "doit contenir un objet JSON")],
)
def test_an_unreadable_document_exits_with_2(tmp_path: Path, content: str, message: str) -> None:
    result = runner.invoke(
        _cli(frais=FRAIS), ["check", "pack", _document(tmp_path, content), "--type", "frais"]
    )

    assert result.exit_code == 2
    assert message in result.output


def test_an_unknown_type_exits_with_2(tmp_path: Path) -> None:
    result = runner.invoke(
        _cli(frais=FRAIS), ["check", "pack", _document(tmp_path, "{}"), "--type", "contrat"]
    )

    assert result.exit_code == 2
    assert "type de document inconnu 'contrat'" in result.output
