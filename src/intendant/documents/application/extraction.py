"""Extraction de PDF texte, validation et transmission à l'étape de contrôles."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
from typing import Any

from intendant.documents.application.catalog import DocumentTypeCatalog
from intendant.documents.application.errors import DocumentsError, ExtractionUnavailableError
from intendant.documents.application.ports import (
    DocumentExtractionModel,
    DocumentStore,
    IngestionAudit,
    PositionedPdf,
    PositionedPdfReader,
)
from intendant.documents.domain.document_type import DocumentType
from intendant.documents.domain.extraction import verified_fields
from intendant.documents.domain.ingestion import storage_key

EXTRACTION_STEP = "extraction_pdf"
_FINGERPRINT = re.compile(r"[0-9a-f]{64}")
_ZERO = Decimal(0)


@dataclass(frozen=True, slots=True)
class ExtractionReply:
    """Réponse JSON non fiable et coût de l'appel, même en cas de JSON invalide."""

    payload: Mapping[str, Any] | None
    cost_eur: Decimal


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    reason: str | None
    data: dict[str, Any]


def document_reference_matches(org_unit: str, inputs: Mapping[str, str]) -> bool:
    """Lie une référence stockée à l'UO du traitement avant toute lecture."""
    fingerprint = inputs["empreinte"]
    return bool(_FINGERPRINT.fullmatch(fingerprint)) and inputs["cle"] == storage_key(
        org_unit, fingerprint
    )


@dataclass(frozen=True, slots=True)
class ExtractTextPdf:
    store: DocumentStore
    reader: PositionedPdfReader
    catalog: DocumentTypeCatalog
    model: DocumentExtractionModel
    audit: IngestionAudit

    def execute(self, org_unit: str, inputs: Mapping[str, str]) -> ExtractionResult:
        """Extrait la pièce et produit le résultat ou le motif de blocage auditable."""
        valid_reference = document_reference_matches(org_unit, inputs)
        resource = f"{inputs['source']}/{inputs['empreinte']}" if valid_reference else ""
        result = (
            self._extract(org_unit, inputs) if valid_reference else _blocked("reference_invalide")
        )
        outcome = "extraite" if result.reason is None else "bloquee"
        self.audit.record(
            f"documents.extraction.{outcome}",
            org_unit,
            outcome=result.reason or outcome,
            resource=resource,
        )
        return result

    def _extract(self, org_unit: str, inputs: Mapping[str, str]) -> ExtractionResult:
        try:
            content = self._read_original(inputs)
            types = self.catalog.types_for(org_unit).types
            with self.reader.open(content) as pdf:
                return self._classify(org_unit, pdf, types)
        except (KeyError, OSError):
            return _blocked("stockage_indisponible")
        except ExtractionUnavailableError as error:
            return _blocked(error.reason)
        except DocumentsError:
            return _blocked("catalogue_indisponible")

    def _read_original(self, inputs: Mapping[str, str]) -> bytes:
        content = self.store.get(inputs["cle"])
        if sha256(content).hexdigest() != inputs["empreinte"]:
            raise ExtractionUnavailableError("empreinte_incoherente")
        return content

    def _classify(
        self, org_unit: str, pdf: PositionedPdf, types: tuple[DocumentType, ...]
    ) -> ExtractionResult:
        classification = self.model.classify(org_unit, pdf.pages, types)
        cost = classification.cost_eur
        payload = classification.payload
        if payload is None or type(payload.get("piece_unique")) is not bool:
            return _blocked("classification_invalide", cost)
        if not payload["piece_unique"]:
            return _blocked("piece_unique_non_etablie", cost)
        chosen = next(
            (candidate for candidate in types if candidate.name == payload.get("type")), None
        )
        if chosen is None:
            return _blocked("type_inconnu", cost)
        return self._fields(org_unit, pdf, chosen, cost)

    def _fields(
        self, org_unit: str, pdf: PositionedPdf, chosen: DocumentType, cost: Decimal
    ) -> ExtractionResult:
        try:
            answer = self.model.extract(org_unit, pdf.pages, chosen)
        except ExtractionUnavailableError as error:
            return _blocked(error.reason, cost)
        cost += answer.cost_eur
        payload = answer.payload or {}
        fields, proofs = payload.get("champs"), payload.get("preuves")
        if not isinstance(fields, dict) or not isinstance(proofs, dict):
            return _blocked("reponse_invalide", cost)
        retained, evidence = verified_fields(fields, proofs, pdf.locate)
        valid = self.catalog.fields.verified_document(chosen.fields, retained)
        if valid is None or not valid:
            return _blocked("champs_invalides", cost)
        return ExtractionResult(
            None,
            {
                "type": chosen.name,
                "champs": valid,
                "preuves": {
                    path: proof
                    for path, proof in evidence.items()
                    if path.split(".", 1)[0] in valid
                },
                "cout_llm_eur": str(cost),
            },
        )


def _blocked(reason: str, cost: Decimal = _ZERO) -> ExtractionResult:
    return ExtractionResult(reason, {"motif_extraction": reason, "cout_llm_eur": str(cost)})
