"""Faux adaptateurs S16."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from decimal import Decimal

from intendant.documents.application.errors import ExtractionUnavailableError
from intendant.documents.application.extraction import ExtractionReply
from intendant.documents.application.ports import DEFAULT_EXTRACTION_CONTEXT, ExtractionContext
from intendant.documents.domain.document_type import DocumentType
from intendant.documents.domain.extraction import Box


@dataclass(frozen=True, slots=True)
class FixedPdf:
    pages: tuple[str, ...] = ("Facture F-42",)

    def locate(self, page: int, quote: str) -> tuple[Box, ...]:
        return (
            ((20, 10, 90, 30),)
            if 1 <= page <= len(self.pages) and quote in self.pages[page - 1]
            else ()
        )


class FixedPdfReader:
    @contextmanager
    def open(self, content: bytes) -> Iterator[FixedPdf]:
        if not content.startswith(b"%PDF-"):
            raise ExtractionUnavailableError("pdf_illisible")
        yield FixedPdf()


@dataclass(slots=True)
class ReplayedExtractionModel:
    classification: ExtractionReply = field(
        default_factory=lambda: ExtractionReply(
            {"type": "ticket", "piece_unique": True}, Decimal("0.01")
        )
    )
    extraction: ExtractionReply = field(
        default_factory=lambda: ExtractionReply(
            {
                "champs": {"numero": "F-42"},
                "preuves": {
                    "numero": {
                        "confiance": 0.9,
                        "citations": [{"page": 1, "texte": "Facture F-42"}],
                    }
                },
            },
            Decimal("0.02"),
        )
    )
    failure: str = ""
    calls: list[tuple[str, str]] = field(default_factory=list)

    def classify(
        self, org_unit: str, pages: tuple[str, ...], types: tuple[DocumentType, ...]
    ) -> ExtractionReply:
        assert pages
        assert types
        self.calls.append((org_unit, "classification"))
        return self.classification

    def extract(
        self,
        org_unit: str,
        pages: tuple[str, ...],
        document_type: DocumentType,
        *,
        context: ExtractionContext = DEFAULT_EXTRACTION_CONTEXT,
    ) -> ExtractionReply:
        assert pages
        assert document_type.fields
        assert context.known_fields is None or all(context.known_fields)
        assert context.first_page is None or context.first_page >= 1
        self.calls.append((org_unit, "extraction"))
        if self.failure:
            raise ExtractionUnavailableError(self.failure)
        return self.extraction
