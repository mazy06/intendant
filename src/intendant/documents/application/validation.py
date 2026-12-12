"""Prépare une décision automatique ou une revue et valide les saisies humaines."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from typing import Any, Literal

from intendant.documents.application.catalog import DocumentTypeCatalog
from intendant.documents.application.errors import DocumentsError
from intendant.documents.domain.document_type import DocumentType
from intendant.documents.domain.validation import amount_for, plan_for

DECISION_STEP = "decision_document"
AUTO_ACTOR = "service:documents"
ReviewAudit = Callable[[str, str, str, str, int], None]
KindLookup = Callable[[str, Mapping[str, Any]], DocumentType | None]
HumanDecision = Literal["valider", "rejeter"]


class InvalidReviewError(DocumentsError):
    """La saisie ne peut pas être validée."""


class ReviewConflictError(DocumentsError):
    """La version proposée n'est plus celle en attente."""


@dataclass(frozen=True, slots=True)
class ReviewSubmission:
    version: int
    decision: HumanDecision
    corrections: Mapping[str, Any]
    reason: str | None


@dataclass(frozen=True, slots=True)
class DocumentValidation:
    catalog: DocumentTypeCatalog
    audit: ReviewAudit

    def propose(self, org_unit: str, fingerprint: str, data: Mapping[str, Any]) -> dict[str, Any]:
        try:
            view = self.catalog.types_for(org_unit)
            kinds = {kind.name: kind for kind in view.types}
            limits = view.declared.limits
        except DocumentsError:
            kinds, limits = {}, None

        def annotate(piece: Mapping[str, Any], reference: str) -> dict[str, Any]:
            name = piece.get("type")
            plan = plan_for(piece, kinds.get(name) if isinstance(name, str) else None, limits)
            state = "automatique" if plan.automatic else "en_attente"
            if plan.automatic:
                self.audit(AUTO_ACTOR, org_unit, reference, state, 1)
            return {
                **piece,
                "validation": {
                    "version": 1,
                    "statut": state,
                    "acteur": AUTO_ACTOR if plan.automatic else None,
                    "confiance": plan.confidence,
                    "seuil": plan.threshold,
                    "motifs": list(plan.reasons),
                },
            }

        if data.get("pieces"):
            return {**data, "pieces": [annotate(piece, piece["id"]) for piece in data["pieces"]]}
        return annotate(data, fingerprint)

    def kind_for(self, org_unit: str, piece: Mapping[str, Any]) -> DocumentType | None:
        return _piece_kind(self._types_for(org_unit), piece)

    def invoice_types_for(self, org_unit: str) -> tuple[str, ...]:
        return tuple(kind.name for kind in self._types_for(org_unit) if kind.canonical == "facture")

    def request_kind_lookup(self) -> KindLookup:
        """Réutilise les types d'une unité pendant la consultation en cours."""
        types_for = cache(self._types_for)

        def kind_for(org_unit: str, piece: Mapping[str, Any]) -> DocumentType | None:
            return _piece_kind(types_for(org_unit), piece)

        return kind_for

    def _types_for(self, org_unit: str) -> tuple[DocumentType, ...]:
        try:
            return self.catalog.types_for(org_unit).types
        except DocumentsError:
            return ()

    def can_review(
        self, kind: DocumentType | None, piece: Mapping[str, Any], roles: frozenset[str]
    ) -> bool:
        if kind is None or not kind.approval:
            return False
        fields = piece.get("champs", {})
        amount = amount_for(fields, kind) if fields.get("devise") == "EUR" else None
        roles_needed = kind.approvers_for(amount if amount is not None else Decimal("Infinity"))
        return bool(roles.intersection(roles_needed))

    def review(
        self, piece: Mapping[str, Any], kind: DocumentType, request: ReviewSubmission, actor: str
    ) -> dict[str, Any]:
        state = piece.get("validation", {})
        if state.get("statut") != "en_attente" or state.get("version") != request.version:
            raise ReviewConflictError("Cette version a déjà été traitée.")
        previous = piece.get("champs", {})
        changes = {
            name: value
            for name, value in request.corrections.items()
            if previous.get(name) != value
        }
        reason = (request.reason or "").strip()
        if (changes or request.decision == "rejeter") and not reason:
            raise InvalidReviewError("Un motif est requis pour une correction ou un rejet.")
        if request.decision == "rejeter" and changes:
            raise InvalidReviewError("Les corrections doivent être validées avant enregistrement.")
        properties = kind.fields.get("properties", {})
        fields = {**previous, **changes}
        if request.decision == "valider" and (
            changes.keys() - properties.keys()
            or self.catalog.fields.document_problems(kind.fields, fields)
        ):
            raise InvalidReviewError("Les valeurs saisies ne respectent pas le schéma de la pièce.")
        version = request.version + 1
        status = (
            "rejetee" if request.decision == "rejeter" else "corrigee" if changes else "validee"
        )
        result = {
            **piece,
            "champs": fields,
            "validation": {
                **state,
                "version": version,
                "statut": status,
                "acteur": actor,
                "motif": reason,
            },
        }
        if changes:
            result["candidat_evaluation"] = {
                "version": version,
                "corrections": {
                    name: {"avant": previous.get(name), "apres": value}
                    for name, value in changes.items()
                },
            }
            result["preuves"] = {
                path: proof
                for path, proof in piece.get("preuves", {}).items()
                if path.split(".", 1)[0] not in changes
            }
        return result


def _piece_kind(kinds: tuple[DocumentType, ...], piece: Mapping[str, Any]) -> DocumentType | None:
    name = piece.get("type")
    return next((kind for kind in kinds if kind.name == name), None)


def pending_pieces(data: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    return [
        piece
        for piece in data.get("pieces", [data])
        if piece.get("validation", {}).get("statut") == "en_attente"
    ]
