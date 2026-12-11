"""Documents d'achat : montants, affichage localisé et champs attendus."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from intendant.demo.domain.documents import (
    BusinessDocument,
    DocumentKind,
    DocumentLine,
    all_fields,
    format_amount,
    format_date,
    format_iban,
    header_fields,
    payment_field,
)
from intendant.demo.domain.model import Party

pytestmark = pytest.mark.unit


def _party(party_id: str, country: str, siren: str | None = None) -> Party:
    return Party(
        id=party_id,
        name=f"Société {party_id}",
        country=country,
        entity="exemple-france",
        street="1 rue Exemple",
        postal_code="69007",
        city="Lyon",
        email="factures@exemple.test",
        vat_number="FR40123456824",
        siren=siren,
        iban="FR7699900000000000000000000",
    )


def _document(kind: DocumentKind = DocumentKind.INVOICE, **changes: object) -> BusinessDocument:
    values: dict[str, object] = {
        "kind": kind,
        "number": "2026/00042",
        "issue_date": date(2026, 3, 4),
        "language": "fr",
        "org_unit": "exemple-france/bu-services",
        "seller": _party("F-FR-0001", "FR", siren="404833048"),
        "buyer": _party("E-FR-01", "FR"),
        "lines": (
            DocumentLine("P-0001", "Joint torique inox", 3, "PCE", Decimal("12.50")),
            DocumentLine("P-0002", "Huile hydraulique", 7, "L", Decimal("3.335")),
        ),
        "vat_rate": Decimal("20.00"),
        "layout": "classique",
        "due_date": date(2026, 4, 3),
        "order_number": "BC-FR-2026-00001",
    }
    values.update(changes)
    return BusinessDocument(**values)  # type: ignore[arg-type]  # valeurs de test assemblées


def test_totals_round_each_line_then_vat_on_the_net_total() -> None:
    document = _document()
    assert [line.net for line in document.lines] == [Decimal("37.50"), Decimal("23.35")]
    assert document.net_total == Decimal("60.85")
    assert document.vat_total == Decimal("12.17")
    assert document.gross_total == Decimal("73.02")


@pytest.mark.parametrize(
    ("value", "language", "expected"),
    [
        (Decimal("1234.5"), "fr", "1 234,50"),
        (Decimal("1234.5"), "de", "1.234,50"),
        (Decimal("1234567.891"), "fr", "1 234 567,89"),
        (Decimal("0.005"), "de", "0,01"),
        (Decimal("12"), "fr", "12,00"),
    ],
)
def test_amounts_are_displayed_the_local_way(value: Decimal, language: str, expected: str) -> None:
    assert format_amount(value, language) == expected


def test_dates_and_iban_are_displayed_the_local_way() -> None:
    assert format_date(date(2026, 3, 4), "fr") == "04/03/2026"
    assert format_date(date(2026, 3, 4), "de") == "04.03.2026"
    assert format_iban("FR7699900000000000000000000") == "FR76 9990 0000 0000 0000 0000 000"


def test_field_value_is_normalised_and_text_is_displayed() -> None:
    fields = {f.name: f for f in all_fields(_document())}
    assert (fields["date"].value, fields["date"].text) == ("2026-03-04", "04/03/2026")
    assert (fields["total_ttc"].value, fields["total_ttc"].text) == ("73.02", "73,02")
    assert fields["lignes[1].quantite"].value == "7"
    assert fields["lignes[1].prix_unitaire"].value == "3.34"
    assert fields["fournisseur_iban"].text.startswith("FR76 9990")


def test_order_has_neither_due_date_nor_bank_details() -> None:
    order = _document(DocumentKind.ORDER, due_date=None, order_number=None)
    names = {f.name for f in all_fields(order)}
    assert {"echeance", "commande", "fournisseur_iban"}.isdisjoint(names)
    assert payment_field(order) is None


def test_credit_note_refers_to_its_invoice_and_german_seller_has_no_siren() -> None:
    credit = _document(
        DocumentKind.CREDIT_NOTE,
        invoice_number="RE-2026-0001",
        seller=_party("F-DE-0001", "DE"),
    )
    names = [f.name for f in header_fields(credit)]
    assert "facture_origine" in names
    assert "fournisseur_siren" not in names


def test_file_names_are_unique_per_supplier_and_safe() -> None:
    invoice = _document()
    order = _document(DocumentKind.ORDER, number="BC-FR-2026-00001")
    assert invoice.path("pdf") == "documents/exemple-france/factures/F-FR-0001_2026-00042.pdf"
    assert order.path("pdf") == "documents/exemple-france/commandes/BC-FR-2026-00001.pdf"
