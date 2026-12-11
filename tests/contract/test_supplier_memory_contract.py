"""Contrat de lecture de la mémoire, avec un faux et le fichier de pack."""

from __future__ import annotations

import json
from collections.abc import Set
from pathlib import Path

import pytest

from intendant.documents.application.ports import SupplierMemory
from intendant.documents.domain.supplier_memory import (
    ApprovedSupplierExample,
    FieldZone,
    SupplierHint,
)
from intendant.documents.infrastructure.supplier_memory import PackSupplierMemory

pytestmark = pytest.mark.contract
UNIT = "fr/services"
VAT = "FR15000000001"
REF = "correction-1a17f0e2c119de01"
APPROVED = ApprovedSupplierExample(REF, SupplierHint("total_tva", FieldZone.TOTALS))


def _row(**overrides: str) -> dict[str, str]:
    return {
        "reference": REF,
        "uo": UNIT,
        "type": "facture",
        "fournisseur_tva": VAT,
        "statut": "approuve",
        "champ": "total_tva",
        "zone": "totaux",
        **overrides,
    }


def _save(root: Path, unit: str, *rows: dict[str, str]) -> Path:
    path = root / (unit or "_groupe") / "exemples.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"uo": unit, "exemples": rows}), encoding="utf-8")
    return path


class FixedMemory:
    def approved_examples(
        self, org_unit: str, vat: str, document_type: str, fields: Set[str]
    ) -> tuple[ApprovedSupplierExample, ...]:
        if (org_unit, vat, document_type) == (UNIT, VAT, "facture") and "total_tva" in fields:
            return (APPROVED,)
        return ()


@pytest.fixture(params=["faux", "pack"])
def memory(request: pytest.FixtureRequest, tmp_path: Path) -> SupplierMemory:
    if request.param == "faux":
        return FixedMemory()
    _save(
        tmp_path,
        UNIT,
        _row(valeur_historique="999.99"),
        _row(reference="correction-1a17f0e2c119de02", statut="retire", champ="echeance"),
        _row(reference="correction-1a17f0e2c119de03", statut="a_valider", champ="date"),
        _row(reference="correction-1a17f0e2c119de04", uo="fr/equipements", champ="date"),
    )
    return PackSupplierMemory(tmp_path)


def test_remet_uniquement_le_repere_approuve_et_sa_reference(memory: SupplierMemory) -> None:
    assert memory.approved_examples(UNIT, VAT, "facture", {"total_tva", "echeance", "date"}) == (
        APPROVED,
    )
    assert memory.approved_examples(UNIT, VAT, "facture", {"echeance"}) == ()


@pytest.mark.parametrize(
    ("unit", "vat", "kind"),
    [
        ("fr", VAT, "facture"),
        ("fr/equipements", VAT, "facture"),
        ("fr/services/comptabilite", VAT, "facture"),
        ("", VAT, "facture"),
        (UNIT, "FR18000000002", "facture"),
        (UNIT, VAT, "avoir"),
    ],
)
def test_la_recherche_ne_change_ni_unite_ni_fournisseur_ni_type(
    memory: SupplierMemory, unit: str, vat: str, kind: str
) -> None:
    assert memory.approved_examples(unit, vat, kind, {"total_tva"}) == ()


def test_retrait_et_absence_de_fichier_prennent_effet_sans_ecriture(tmp_path: Path) -> None:
    path = _save(tmp_path, UNIT, _row())
    adapter = PackSupplierMemory(tmp_path)
    initial = path.read_bytes()

    assert adapter.approved_examples(UNIT, VAT, "facture", {"total_tva"}) == (APPROVED,)
    assert path.read_bytes() == initial
    _save(tmp_path, UNIT, _row(statut="retire"))
    assert adapter.approved_examples(UNIT, VAT, "facture", {"total_tva"}) == ()
    path.unlink()
    assert adapter.approved_examples(UNIT, VAT, "facture", {"total_tva"}) == ()
    assert not path.exists()


def test_conflit_de_statut_et_reperes_libres_sont_refuses(tmp_path: Path) -> None:
    _save(
        tmp_path,
        UNIT,
        _row(),
        _row(statut="retire"),
        _row(reference="correction-1a17f0e2c119de02", zone="ancienne TVA 999.99"),
    )
    assert PackSupplierMemory(tmp_path).approved_examples(UNIT, VAT, "facture", {"total_tva"}) == ()


@pytest.mark.parametrize(
    "content",
    [
        b"{",
        b" " * (128 * 1024 + 1),
        json.dumps({"uo": "fr/equipements", "exemples": [_row()]}).encode(),
    ],
)
def test_instantane_invalide_ou_trop_grand_est_ignore(tmp_path: Path, content: bytes) -> None:
    path = _save(tmp_path, UNIT, _row())
    path.write_bytes(content)
    assert PackSupplierMemory(tmp_path).approved_examples(UNIT, VAT, "facture", {"total_tva"}) == ()


def test_groupe_et_lien_symbolique_ne_sont_pas_un_repli_pour_la_bu(tmp_path: Path) -> None:
    parent = _save(tmp_path, "", _row(uo=""))
    path = _save(tmp_path, UNIT, _row())
    path.unlink()
    path.symlink_to(parent)
    memory = PackSupplierMemory(tmp_path)

    assert memory.approved_examples("", VAT, "facture", {"total_tva"}) == (APPROVED,)
    assert memory.approved_examples(UNIT, VAT, "facture", {"total_tva"}) == ()
