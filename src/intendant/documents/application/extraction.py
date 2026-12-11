"""Extraction d'une source visuelle et validation avant les contrôles métier."""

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
    PositionedDocument,
    PositionedReader,
)
from intendant.documents.domain.document_type import DocumentType
from intendant.documents.domain.extraction import verified_fields, xml_proofs
from intendant.documents.domain.ingestion import Mime, detect_mime, storage_key

EXTRACTION_STEP = "extraction_pdf"  # identifiant enregistré dans les traitements existants
_FINGERPRINT = re.compile(r"[0-9a-f]{64}")
_ZERO = Decimal(0)
_XML_METADATA = ("format", "type", "incoherences", "revues")


@dataclass(frozen=True, slots=True)
class ExtractionReply:
    """Réponse JSON non fiable et coût de l'appel, même en cas de JSON invalide."""

    payload: Mapping[str, Any] | None
    cost_eur: Decimal


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    reason: str | None
    data: dict[str, Any]


@dataclass(frozen=True, slots=True)
class _Source:
    document: PositionedDocument
    mime: Mime
    previous: Mapping[str, Any]

    @property
    def xml_fields(self) -> Mapping[str, Any]:
        fields = self.previous.get("champs")
        return fields if isinstance(fields, dict) else {}

    def xml_evidence(self) -> dict[str, Any]:
        return xml_proofs(self.xml_fields, self.document.pages, self.document.locate)


def document_reference_matches(org_unit: str, inputs: Mapping[str, str]) -> bool:
    """Lie une référence stockée à l'UO du traitement avant toute lecture."""
    fingerprint = inputs["empreinte"]
    return bool(_FINGERPRINT.fullmatch(fingerprint)) and inputs["cle"] == storage_key(
        org_unit, fingerprint
    )


@dataclass(frozen=True, slots=True)
class ExtractDocument:
    store: DocumentStore
    reader: PositionedReader
    catalog: DocumentTypeCatalog
    model: DocumentExtractionModel
    audit: IngestionAudit

    def execute(
        self,
        org_unit: str,
        inputs: Mapping[str, str],
        previous: Mapping[str, Any] | None = None,
    ) -> ExtractionResult:
        """Extrait la pièce et produit le résultat ou le motif de blocage auditable."""
        valid_reference = document_reference_matches(org_unit, inputs)
        resource = f"{inputs['source']}/{inputs['empreinte']}" if valid_reference else ""
        result = (
            self._extract(org_unit, inputs, previous or {})
            if valid_reference
            else _blocked("reference_invalide")
        )
        if valid_reference and previous and result.reason and "resultat_partiel" not in result.data:
            result = _with_partial(result, previous, xml_proofs(previous.get("champs", {})))
        outcome = "extraite" if result.reason is None else "bloquee"
        self.audit.record(
            f"documents.extraction.{outcome}",
            org_unit,
            outcome=result.reason or outcome,
            resource=resource,
        )
        return result

    def _extract(
        self, org_unit: str, inputs: Mapping[str, str], previous: Mapping[str, Any]
    ) -> ExtractionResult:
        try:
            content = self._read_original(inputs)
            return self._extract_visual(org_unit, content, previous)
        except (KeyError, OSError):
            return _blocked("stockage_indisponible")
        except ExtractionUnavailableError as error:
            return _blocked(error.reason)
        except DocumentsError:
            return _blocked("catalogue_indisponible")

    def _extract_visual(
        self, org_unit: str, content: bytes, previous: Mapping[str, Any]
    ) -> ExtractionResult:
        mime = detect_mime(content)
        if mime is None or mime is Mime.XML:
            return _blocked("sans_source_visuelle")
        types = self.catalog.types_for(org_unit).types
        with self.reader.open(content) as document:
            source = _Source(document, mime, previous)
            if previous:
                return self._complement(org_unit, source, types)
            return self._classify(org_unit, source, types)

    def _read_original(self, inputs: Mapping[str, str]) -> bytes:
        content = self.store.get(inputs["cle"])
        if sha256(content).hexdigest() != inputs["empreinte"]:
            raise ExtractionUnavailableError("empreinte_incoherente")
        return content

    def _classify(
        self, org_unit: str, source: _Source, types: tuple[DocumentType, ...]
    ) -> ExtractionResult:
        classification = self.model.classify(org_unit, source.document.pages, types)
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
        return self._fields(org_unit, source, chosen, cost)

    def _complement(
        self, org_unit: str, source: _Source, types: tuple[DocumentType, ...]
    ) -> ExtractionResult:
        chosen = next((kind for kind in types if kind.name == source.previous.get("type")), None)
        result = (
            self._fields(org_unit, source, chosen, _ZERO)
            if chosen is not None
            else _blocked("type_inconnu")
        )
        if result.reason:
            return _with_partial(result, source.previous, source.xml_evidence())
        return result

    def _fields(
        self, org_unit: str, source: _Source, chosen: DocumentType, cost: Decimal
    ) -> ExtractionResult:
        try:
            answer = self.model.extract(
                org_unit,
                source.document.pages,
                chosen,
                known_fields=tuple(sorted(source.xml_fields)) if source.previous else None,
            )
        except ExtractionUnavailableError as error:
            return _blocked(error.reason, cost)
        return self._verify_fields(source, chosen, answer, cost + answer.cost_eur)

    def _verify_fields(
        self, source: _Source, chosen: DocumentType, answer: ExtractionReply, cost: Decimal
    ) -> ExtractionResult:
        payload = answer.payload or {}
        if source.previous and payload and payload.get("piece_unique") is not True:
            return _blocked("piece_unique_non_etablie", cost)
        fields, proofs = payload.get("champs"), payload.get("preuves")
        if not isinstance(fields, dict) or not isinstance(proofs, dict):
            return _blocked("reponse_invalide", cost)
        xml_fields = source.xml_fields
        candidates = {name: value for name, value in fields.items() if name not in xml_fields}
        retained, evidence = verified_fields(
            candidates, proofs, source.document.locate, pixels=source.mime.is_image
        )
        valid = self.catalog.fields.verified_document(chosen.fields, {**xml_fields, **retained})
        required = xml_fields.keys() | set(source.previous.get("manquants", ()))
        if not valid or not required <= valid.keys():
            return _blocked("champs_invalides", cost)
        return ExtractionResult(
            None,
            {
                **_xml_metadata(source.previous),
                "type": chosen.name,
                "champs": valid,
                "preuves": {
                    path: proof
                    for path, proof in (evidence | source.xml_evidence()).items()
                    if path.split(".", 1)[0] in valid
                },
                "cout_llm_eur": str(cost),
            },
        )


def _xml_metadata(previous: Mapping[str, Any]) -> dict[str, Any]:
    return {name: previous[name] for name in _XML_METADATA if name in previous}


def _with_partial(
    result: ExtractionResult, previous: Mapping[str, Any], proofs: dict[str, Any]
) -> ExtractionResult:
    return ExtractionResult(
        result.reason,
        {
            **_xml_metadata(previous),
            **result.data,
            "resultat_partiel": {
                "champs": previous.get("champs", {}),
                "preuves": proofs,
                "manquants": previous.get("manquants", []),
            },
        },
    )


def _blocked(reason: str, cost: Decimal = _ZERO) -> ExtractionResult:
    return ExtractionResult(reason, {"motif_extraction": reason, "cout_llm_eur": str(cost)})
