"""Le rapprochement de l'IBAN utilise uniquement le référentiel d'une UO."""

import json
from pathlib import Path

import pytest

from intendant.documents.domain.controls import SupplierAccount
from intendant.documents.infrastructure.supplier_directory import PackSupplierDirectory

pytestmark = pytest.mark.contract


def test_fournisseur_ambigu_ou_hors_uo_n_est_pas_etabli(tmp_path: Path) -> None:
    unit = "fr/services"
    path = tmp_path / unit / "fournisseurs.json"
    path.parent.mkdir(parents=True)
    row = {"tva": "FR17655830420", "siren": "655830420", "iban": "FR7699969693287090321739968"}
    directory = PackSupplierDirectory(tmp_path)
    path.write_text(json.dumps({"uo": unit, "fournisseurs": [row]}), encoding="utf-8")
    assert directory.bank_identity(unit, "FR:655830420") == SupplierAccount(row["iban"])
    assert directory.bank_identity("fr/equipements", "FR:655830420") is None
    path.write_text(json.dumps({"uo": "fr/equipements", "fournisseurs": [row]}), encoding="utf-8")
    assert directory.bank_identity(unit, "FR:655830420") is None
    path.write_text(json.dumps({"uo": unit, "fournisseurs": [row, row]}), encoding="utf-8")
    assert directory.bank_identity(unit, "FR:655830420") is None
