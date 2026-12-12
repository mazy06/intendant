"""Matérialise la décision persistée à l'aide d'un adaptateur de brouillon ou CSV."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from intendant.documents.application.catalog import DocumentTypeCatalog
from intendant.documents.application.errors import DocumentsError
from intendant.documents.application.ports import DraftDestination, IngestionAudit
from intendant.documents.domain.document_type import Action
from intendant.documents.domain.draft import DraftError, supplier_draft

DRAFT_STEP = "action_erp"
DRAFT_RETRY = "attente_reprise_erp"
APPROVED_DRAFT_STATUSES = {"automatique", "validee", "corrigee"}
_FINISHED = {"brouillon_cree", "csv_exporte", "non_requise"}


@dataclass(frozen=True, slots=True)
class CreateDrafts:
    catalog: DocumentTypeCatalog
    destination: Callable[[str], tuple[str, DraftDestination]]
    csv: DraftDestination
    audit: IngestionAudit
    allowed: Callable[[str, str, Mapping[str, Any]], bool] | None = None

    paused: Callable[[str], bool] | None = None

    def execute(self, unit: str, fingerprint: str, data: Mapping[str, Any]) -> dict[str, Any]:
        if parts := data.get("pieces"):
            return {**data, "pieces": [self._piece(unit, p["id"], p) for p in parts]}
        return self._piece(unit, fingerprint, data)

    def _piece(self, unit: str, ref: str, piece: Mapping[str, Any]) -> dict[str, Any]:
        if piece.get("validation", {}).get("statut") not in APPROVED_DRAFT_STATUSES:
            return dict(piece)
        if piece.get(DRAFT_STEP, {}).get("statut") in _FINISHED:
            return dict(piece)
        try:
            result = self._send(unit, ref, piece)
        except DraftError as error:
            result = {"statut": "a_reprendre", "motif": str(error)}
        except DocumentsError:
            result = {"statut": "a_reprendre", "motif": "catalogue_indisponible"}
        previous = piece.get(DRAFT_STEP, {})
        managed = previous.get("statut") == "attente_demande" or previous.get("mcp_managed")
        self.audit.record("documents.action_erp", unit, outcome=result["statut"], resource=ref)
        return {**piece, DRAFT_STEP: {**result, "mcp_managed": True} if managed else result}

    def _send(self, unit: str, ref: str, piece: Mapping[str, Any]) -> dict[str, str]:
        kind = next(
            (k for k in self.catalog.types_for(unit).types if k.name == piece.get("type")), None
        )
        if kind is None:
            raise DraftError("type_indisponible")
        if kind.canonical != "facture" or kind.action is Action.NONE:
            return {"statut": "non_requise"}
        if self.allowed is not None and not self.allowed(unit, ref, piece):
            return {"statut": "attente_demande"}
        if self.paused is not None and self.paused(unit):
            raise DraftError("arret_gouvernance")
        draft = supplier_draft(unit, ref, piece["champs"])
        target, writer = (
            ("csv", self.csv) if kind.action is Action.CSV_EXPORT else self.destination(unit)
        )
        return {
            "statut": "csv_exporte" if target == "csv" else "brouillon_cree",
            "destination": target,
            "reference": writer.save(unit, draft),
        }


def needs_draft_retry(data: Mapping[str, Any]) -> bool:
    return any(
        p.get(DRAFT_STEP, {}).get("statut") in {"a_reprendre", "attente_demande"}
        for p in data.get("pieces", [data])
    )
