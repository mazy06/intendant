"""Exécute les contrôles déclarés avant que la pièce puisse être validée."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

from intendant.documents.application.catalog import DocumentTypeCatalog
from intendant.documents.application.errors import DocumentsError
from intendant.documents.application.ports import (
    Clock,
    DuplicateIndex,
    IngestionAudit,
    SupplierDirectory,
)
from intendant.documents.domain.controls import (
    Check,
    check_fields,
    compact,
    duplicate_key,
    supplier_identity,
)
from intendant.documents.domain.document_type import Control, DocumentType, HumanReview

CONTROLS_STEP = "controles_deterministes"
CONTROLS_REVIEW_STEP = "attente_revue_controles"
VALIDATION_WAIT_STEP = "attente_validation"


@dataclass(frozen=True, slots=True)
class CheckDocuments:
    catalog: DocumentTypeCatalog
    duplicates: DuplicateIndex
    suppliers: SupplierDirectory
    clock: Clock
    audit: IngestionAudit

    def execute(
        self, org_unit: str, fingerprint: str, previous: Mapping[str, Any]
    ) -> dict[str, Any]:
        try:
            types = {kind.name: kind for kind in self.catalog.types_for(org_unit).types}
        except DocumentsError:
            types = {}
        today = self.clock.now().date()
        if parts := previous.get("pieces"):
            pieces = [self._piece(org_unit, part["id"], part, types, today) for part in parts]
            outcome = (
                "a_revoir"
                if any(p["bilan_controles"] == "a_revoir" for p in pieces)
                else "conforme"
            )
            result = {**previous, "pieces": pieces, "bilan_controles": outcome}
        else:
            result = self._piece(org_unit, fingerprint, previous, types, today)
        self.audit.record(
            "documents.controles", org_unit, outcome=result["bilan_controles"], resource=fingerprint
        )
        return result

    def _piece(
        self,
        org_unit: str,
        reference: str,
        piece: Mapping[str, Any],
        types: Mapping[str, DocumentType],
        today: date,
    ) -> dict[str, Any]:
        kind = types.get(piece.get("type", ""))
        fields = piece.get("champs")
        previous_reviews = list(piece.get("revues", ()))
        if kind is None or not isinstance(fields, dict):
            return _result(piece, [], [*previous_reviews, "controles_indisponibles"])
        supplier = supplier_identity(fields)
        family = kind.canonical or kind.name
        checks = [
            self._duplicate(org_unit, reference, family, supplier, fields)
            if control is Control.DUPLICATE
            else check_fields(control, fields, today)
            for control in kind.controls
        ]
        if self.catalog.fields.document_problems(kind.fields, fields):
            previous_reviews.append("schema_invalide")
        if any(check.reason == HumanReview.LIKELY_DUPLICATE for check in checks):
            previous_reviews.append(HumanReview.LIKELY_DUPLICATE.value)
        if family in {"facture", "avoir"}:
            previous_reviews.extend(self._supplier_reviews(org_unit, supplier, fields))
        return _result(piece, checks, previous_reviews)

    def _duplicate(
        self,
        org_unit: str,
        reference: str,
        family: str,
        supplier: str | None,
        fields: Mapping[str, Any],
    ) -> Check:
        key = duplicate_key(org_unit, family, supplier, fields)
        if key is None:
            return Check(Control.DUPLICATE, "indisponible", "cle_doublon_incomplete")
        try:
            prior = self.duplicates.register(org_unit, reference, key)
        except OSError:
            return Check(Control.DUPLICATE, "indisponible", "index_doublons_indisponible")
        if prior is not None:
            return Check(Control.DUPLICATE, "anomalie", HumanReview.LIKELY_DUPLICATE.value, prior)
        return Check(Control.DUPLICATE)

    def _supplier_reviews(
        self, org_unit: str, supplier: str | None, fields: Mapping[str, Any]
    ) -> tuple[str, ...]:
        account = self.suppliers.bank_identity(org_unit, supplier) if supplier else None
        if account is None:
            return (HumanReview.UNKNOWN_SUPPLIER.value,)
        iban = compact(fields.get("fournisseur_iban"))
        if iban and iban != account.iban:
            return (HumanReview.IBAN_CHANGE.value,)
        return ()


def _result(piece: Mapping[str, Any], checks: list[Check], reviews: list[str]) -> dict[str, Any]:
    review_required = bool(reviews) or any(c.status in {"anomalie", "indisponible"} for c in checks)
    return {
        **piece,
        "controles": [check.data() for check in checks],
        "revues": list(dict.fromkeys(reviews)),
        "bilan_controles": "a_revoir" if review_required else "conforme",
    }
