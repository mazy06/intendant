"""Projection minimale des pièces approuvées pour la recherche fournisseur."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from intendant.documents.application.drafts import APPROVED_DRAFT_STATUSES
from intendant.documents.application.extraction import document_reference_matches
from intendant.documents.domain.controls import normalized_vat, supplier_identity
from intendant.documents.domain.supplier_context import SupplierObservation, SupplierSource


class DocumentRun(Protocol):
    @property
    def run_id(self) -> str: ...
    @property
    def org_unit(self) -> str: ...
    @property
    def inputs(self) -> Mapping[str, str]: ...
    @property
    def data(self) -> Mapping[str, Any]: ...


@dataclass(frozen=True, slots=True)
class SupplierEntry:
    kind: str
    observation: SupplierObservation


@dataclass(frozen=True, slots=True)
class SupplierQuery:
    tax: str
    excluded_piece: str
    scopes: tuple[tuple[str, str], ...]
    offset: int
    limit: int


def lot_pieces(run: DocumentRun) -> list[dict[str, Any]]:
    pieces = run.data.get("pieces")
    return pieces if isinstance(pieces, list) else []


def pieces_with_ids(run: DocumentRun) -> Sequence[tuple[str, Mapping[str, Any]]]:
    parts = lot_pieces(run)
    return [(piece_id(run, part), part) for part in parts] if parts else [(run.run_id, run.data)]


def piece_id(run: DocumentRun, part: Mapping[str, Any] | None) -> str:
    return f"{run.run_id}--{part['id']}" if part is not None else run.run_id


def piece_reference(run: DocumentRun, data: Mapping[str, Any]) -> str:
    fields = data.get("champs", {})
    reference = fields.get("numero") if isinstance(fields, dict) else None
    return reference if isinstance(reference, str) and reference else run.inputs["empreinte"][:12]


def supplier_entries(run: DocumentRun) -> tuple[SupplierEntry, ...]:
    if not document_reference_matches(run.org_unit, run.inputs):
        return ()
    return tuple(
        entry
        for identifier, data in pieces_with_ids(run)
        if (entry := supplier_entry(run, identifier, data)) is not None
    )


def supplier_entry(
    run: DocumentRun, identifier: str, data: Mapping[str, Any]
) -> SupplierEntry | None:
    state = data.get("validation", {})
    if not isinstance(state, Mapping) or state.get("statut") not in APPROVED_DRAFT_STATUSES:
        return None
    kind, fields = data.get("type"), data.get("champs")
    if not isinstance(kind, str) or not isinstance(fields, Mapping):
        return None
    name = fields.get("fournisseur_nom")
    tax = normalized_vat(fields.get("fournisseur_tva"))
    if not isinstance(name, str) or not name.strip() or not tax or not supplier_identity(fields):
        return None
    return SupplierEntry(
        kind,
        SupplierObservation(
            name, tax, SupplierSource(identifier, piece_reference(run, data), run.org_unit)
        ),
    )
