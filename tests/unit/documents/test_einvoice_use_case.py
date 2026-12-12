"""Étape `lecture_electronique` : lecture sans LLM, cohérence PDF / XML, suite du traitement."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from intendant.documents.application.einvoice import Next, ReadElectronicInvoice
from intendant.documents.domain.einvoice import EInvoiceFormat, ElectronicInvoice, UnsafeXmlError
from tests.fakes.ingestion import InMemoryStore, RecordingAudit

pytestmark = pytest.mark.unit

FIELDS: dict[str, Any] = {
    "numero": "2026/00363",
    "date": "2026-01-14",
    "fournisseur_nom": "Hydraulique Michel SA",
    "total_ht": "2762.08",
    "total_tva": "552.42",
    "total_ttc": "3314.50",
    "devise": "EUR",
}
VISIBLE = "N° : 2026/00363 Date : 14/01/2026 Total TTC 3 314,50"
INPUTS = {"cle": "exemple-france/abc", "empreinte": "abc", "source": "depot", "type_mime": "x"}


@dataclass
class FixedReader:
    invoice: ElectronicInvoice | None = None
    unsafe: bool = False

    def read(self, content: bytes) -> ElectronicInvoice | None:  # noqa: ARG002 (port)
        if self.unsafe:
            raise UnsafeXmlError("XML non sûr : DTD ou entité déclarée")
        return self.invoice


@dataclass
class FixedText:
    value: str = VISIBLE

    def text(self, content: bytes) -> str:  # noqa: ARG002 (port)
        return self.value


def _use_case(
    reader: FixedReader, text: str = VISIBLE
) -> tuple[ReadElectronicInvoice, RecordingAudit]:
    store = InMemoryStore()
    store.put("exemple-france/abc", b"%PDF-1.7 ...", "application/pdf")
    audit = RecordingAudit()
    return ReadElectronicInvoice(store, reader, FixedText(text), audit), audit


def test_a_complete_einvoice_goes_to_controls_with_its_canonical_data() -> None:
    invoice = ElectronicInvoice(EInvoiceFormat.XRECHNUNG, "facture", FIELDS)
    use_case, audit = _use_case(FixedReader(invoice))

    reading = use_case.execute("exemple-france", INPUTS)

    assert reading.next is Next.CONTROLS
    assert reading.data == {
        "format": "xrechnung",
        "type": "facture",
        "champs": FIELDS,
        "preuves": {name: {"origine": "xml", "zones": []} for name in FIELDS},
    }
    assert audit.events == [("documents.lecture.lue", "exemple-france", "xrechnung", "depot/abc")]


def test_a_coherent_factur_x_goes_to_controls() -> None:
    invoice = ElectronicInvoice(EInvoiceFormat.FACTUR_X, "facture", FIELDS)
    use_case, audit = _use_case(FixedReader(invoice))

    reading = use_case.execute("exemple-france", INPUTS)

    assert reading.next is Next.CONTROLS
    assert "revues" not in reading.data
    assert audit.events[0][:3] == ("documents.lecture.lue", "exemple-france", "factur_x")


def test_a_factur_x_whose_pdf_differs_requires_a_human_review() -> None:
    invoice = ElectronicInvoice(EInvoiceFormat.FACTUR_X, "facture", FIELDS)
    use_case, audit = _use_case(FixedReader(invoice), VISIBLE.replace("314,50", "264,50"))

    reading = use_case.execute("exemple-france", INPUTS)

    assert reading.next is Next.CONTROLS
    assert reading.data["champs"] == FIELDS  # le XML fait foi
    assert reading.data["incoherences"] == ["total_ttc"]
    assert reading.data["revues"] == ["incoherence_pdf_xml"]
    assert audit.events[0][0] == "documents.lecture.incoherente"


def test_an_incomplete_einvoice_goes_to_extraction_with_what_it_read() -> None:
    fields = {k: v for k, v in FIELDS.items() if k != "total_tva"}
    invoice = ElectronicInvoice(EInvoiceFormat.FACTUR_X, "facture", fields)
    use_case, audit = _use_case(FixedReader(invoice))

    reading = use_case.execute("exemple-france", INPUTS)

    assert reading.next is Next.EXTRACTION
    assert reading.data["champs"] == fields
    assert reading.data["manquants"] == ["total_tva"]
    assert audit.events[0][0] == "documents.lecture.incomplete"


def test_missing_xml_total_does_not_count_as_a_conflicting_total() -> None:
    fields = {k: v for k, v in FIELDS.items() if k != "total_ttc"}
    invoice = ElectronicInvoice(EInvoiceFormat.FACTUR_X, "facture", fields)
    use_case, _ = _use_case(FixedReader(invoice))

    reading = use_case.execute("exemple-france", INPUTS)

    assert reading.next is Next.EXTRACTION
    assert reading.data["manquants"] == ["total_ttc"]
    assert "revues" not in reading.data


def test_a_plain_document_goes_to_extraction_unchanged() -> None:
    use_case, audit = _use_case(FixedReader(None))

    reading = use_case.execute("exemple-france", INPUTS)

    assert (reading.next, reading.data) == (Next.EXTRACTION, {})
    assert audit.events == [
        ("documents.lecture.non_electronique", "exemple-france", "aucun", "depot/abc")
    ]


def test_an_unsafe_xml_is_refused_and_nothing_is_read() -> None:
    use_case, audit = _use_case(FixedReader(unsafe=True))

    reading = use_case.execute("exemple-france", INPUTS)

    assert (reading.next, reading.data) == (Next.REFUSAL, {})
    assert audit.events == [
        ("documents.lecture.refuse", "exemple-france", "xml_non_sur", "depot/abc")
    ]


def test_the_document_is_read_from_its_own_key() -> None:
    use_case, _ = _use_case(FixedReader(None))

    with pytest.raises(KeyError):
        use_case.execute("exemple-france", {**INPUTS, "cle": "autre-uo/abc"})
