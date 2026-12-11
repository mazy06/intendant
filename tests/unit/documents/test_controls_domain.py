"""Cas limites des vérifications et de la clé de rapprochement."""

from datetime import date

import pytest

from intendant.documents.domain.controls import check_fields, duplicate_key, supplier_identity
from intendant.documents.domain.document_type import Control

pytestmark = pytest.mark.unit
TODAY = date(2026, 12, 11)


@pytest.mark.parametrize(
    ("control", "fields", "status", "reason"),
    [
        (Control.CONSISTENT_TOTALS, {"total_ht": "100.00"}, "non_applicable", None),
        (
            Control.CONSISTENT_TOTALS,
            {"total_ht": "1e10", "total_ttc": "8.00"},
            "anomalie",
            "montants_invalides",
        ),
        (Control.SIREN_FORMAT, {"fournisseur_siren": "655830421"}, "anomalie", "siren_invalide"),
        (Control.VALID_DATE, {"date": "2026-02-29"}, "anomalie", "date_implausible"),
        (
            Control.VALID_DATE,
            {"date": "2026-03-01", "echeance": "2036-03-01"},
            "anomalie",
            "echeance_implausible",
        ),
        (Control.VALID_DATE, {"date": "2026-12-11"}, "conforme", None),
        (Control.VAT_NUMBER_FORMAT, {}, "non_applicable", None),
        (Control.IBAN_FORMAT, {}, "non_applicable", None),
    ],
)
def test_controles_deterministes(
    control: Control, fields: dict[str, str], status: str, reason: str | None
) -> None:
    check = check_fields(control, fields, TODAY)
    assert (check.status, check.reason) == (status, reason)


def test_identifiants_francais_et_allemands_ne_peuvent_pas_designer_le_meme_fournisseur() -> None:
    assert supplier_identity({"fournisseur_siren": "655 830 420"}) == "FR:655830420"
    assert supplier_identity({"fournisseur_siret": "655.830.420.00007"}) == "FR:655830420"
    assert (
        supplier_identity({"fournisseur_tva": "DE297331733", "fournisseur_siren": "655830420"})
        is None
    )


def test_tva_belge_normalisee_selon_sa_cle() -> None:
    assert supplier_identity({"fournisseur_tva": "BE697449992"}) == "BE0697449992"


def test_normalisation_du_numero_et_de_la_devise_et_cle_incomplete() -> None:
    a = {"numero": "FAC-42", "total_ttc": "120.00", "devise": "EUR"}
    b = {"numero": " fac 42 ", "total_ttc": "120.0", "devise": " eur "}
    assert duplicate_key("fr", "facture", "DE297331733", a) == duplicate_key(
        "fr", "facture", "DE297331733", b
    )
    assert duplicate_key("fr", "facture", None, a) is None
    assert duplicate_key("fr", "facture", "DE297331733", {**a, "numero": " / "}) is None
