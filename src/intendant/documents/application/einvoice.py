"""Cas d'usage : lecture sans LLM d'une facture électronique reçue (étape du traitement)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from intendant.documents.application.ports import (
    DocumentStore,
    ElectronicInvoiceReader,
    IngestionAudit,
    PdfText,
)
from intendant.documents.domain.document_type import HumanReview
from intendant.documents.domain.einvoice import (
    EInvoiceFormat,
    ElectronicInvoice,
    UnsafeXmlError,
    incoherences,
    missing_fields,
)
from intendant.documents.domain.extraction import xml_proofs

__all__ = ["CONTROLS_WAIT_STEP", "EINVOICE_STEP", "Next", "ReadElectronicInvoice", "Reading"]

EINVOICE_STEP = "lecture_electronique"
CONTROLS_WAIT_STEP = "attente_controles"
ACTION = "documents.lecture"


class Next(StrEnum):
    """Suite du traitement après la lecture."""

    CONTROLS = "controles"  # données complètes : contrôles métier (S17)
    EXTRACTION = "extraction"  # document ordinaire ou incomplet : extraction (S16)
    REFUSAL = "refus"  # XML non sûr : le traitement s'arrête


@dataclass(frozen=True, slots=True)
class Reading:
    outcome: str
    next: Next
    data: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ReadElectronicInvoice:
    store: DocumentStore
    reader: ElectronicInvoiceReader
    pdf_text: PdfText
    audit: IngestionAudit

    def execute(self, org_unit: str, inputs: Mapping[str, str]) -> Reading:
        """Lit le document stocké sous `cle`. Audit : le format et le résultat, jamais les
        données de la facture."""
        content = self.store.get(inputs["cle"])
        resource = f"{inputs['source']}/{inputs['empreinte']}"
        try:
            invoice = self.reader.read(content)
        except UnsafeXmlError:
            self.audit.record(
                f"{ACTION}.refuse", org_unit, outcome="xml_non_sur", resource=resource
            )
            return Reading("refuse", Next.REFUSAL)
        if invoice is None:
            reading = Reading("non_electronique", Next.EXTRACTION)
            code = "aucun"
        else:
            reading = self._reading(invoice, content)
            code = invoice.format.code
        self.audit.record(f"{ACTION}.{reading.outcome}", org_unit, outcome=code, resource=resource)
        return reading

    def _reading(self, invoice: ElectronicInvoice, content: bytes) -> Reading:
        data: dict[str, Any] = {
            "format": invoice.format.value,
            "type": invoice.canonical,
            "champs": dict(invoice.fields),
            "preuves": xml_proofs(invoice.fields),
        }
        mismatches: tuple[str, ...] = ()
        if invoice.format is EInvoiceFormat.FACTUR_X:
            mismatches = incoherences(invoice.fields, self.pdf_text.text(content))
        if mismatches:
            data["incoherences"] = list(mismatches)
            data["revues"] = [HumanReview.PDF_XML_MISMATCH.value]
        missing = missing_fields(invoice)
        if missing:
            data["manquants"] = list(missing)
            if invoice.format is EInvoiceFormat.FACTUR_X and invoice.supplier_vat:
                data["fournisseur_tva_xml"] = invoice.supplier_vat
        outcome = "incoherente" if mismatches else "incomplete" if missing else "lue"
        return Reading(outcome, Next.EXTRACTION if missing else Next.CONTROLS, data)
