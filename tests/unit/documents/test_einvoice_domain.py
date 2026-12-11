"""Facture électronique lue : type canonique, champs manquants, cohérence PDF / XML."""

from __future__ import annotations

import pytest

from intendant.documents.domain.einvoice import (
    EInvoiceFormat,
    ElectronicInvoice,
    canonical_type,
    incoherences,
    missing_fields,
)

pytestmark = pytest.mark.unit

FIELDS = {
    "numero": "2026/00363",
    "date": "2026-01-14",
    "fournisseur_nom": "Hydraulique Michel SA",
    "total_ht": "2762.08",
    "total_tva": "552.42",
    "total_ttc": "3314.50",
    "devise": "EUR",
}
PDF_FR = "FACTURE\r\nN° : 2026/00363\r\nDate : 14/01/2026\r\nTotal TTC 3\u202f314,50\r\n"
PDF_DE = "RECHNUNG Nr. 2026/00363 Datum: 14.01.2026 Gesamtbetrag 3.314,50 EUR"


@pytest.mark.parametrize(
    ("code", "expected"),
    [("380", "facture"), ("384", "facture"), ("381", "avoir"), ("261", "avoir"), ("325", None)],
)
def test_canonical_type_comes_from_the_type_code(code: str, expected: str | None) -> None:
    assert canonical_type(code) == expected


def test_a_complete_invoice_misses_nothing() -> None:
    invoice = ElectronicInvoice(EInvoiceFormat.CII, "facture", FIELDS)

    assert missing_fields(invoice) == ()


def test_a_minimum_profile_misses_the_fields_it_does_not_carry() -> None:
    fields = {k: v for k, v in FIELDS.items() if k not in {"total_ht", "total_tva"}}

    assert missing_fields(ElectronicInvoice(EInvoiceFormat.FACTUR_X, "facture", fields)) == (
        "total_ht",
        "total_tva",
    )


def test_a_credit_note_needs_its_original_invoice() -> None:
    assert missing_fields(ElectronicInvoice(EInvoiceFormat.UBL, "avoir", FIELDS)) == (
        "facture_origine",
    )


def test_an_unknown_type_is_reported_as_missing() -> None:
    assert missing_fields(ElectronicInvoice(EInvoiceFormat.UBL, None, FIELDS)) == ("type",)


@pytest.mark.parametrize("text", [PDF_FR, PDF_DE])
def test_a_pdf_showing_the_xml_values_is_coherent(text: str) -> None:
    assert incoherences(FIELDS, text) == ()


def test_a_pdf_showing_another_total_is_incoherent() -> None:
    text = PDF_FR.replace("3\u202f314,50", "3\u202f264,50")

    assert incoherences(FIELDS, text) == ("total_ttc",)


def test_an_unreadable_pdf_is_incoherent_on_every_compared_field() -> None:
    assert incoherences(FIELDS, "") == ("numero", "date", "total_ttc")


def test_a_number_inside_a_longer_one_does_not_count() -> None:
    fields = {**FIELDS, "numero": "F-17"}

    assert "numero" in incoherences(fields, "N° : F-170 14/01/2026 3 314,50")
