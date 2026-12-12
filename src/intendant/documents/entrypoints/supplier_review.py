"""Revue d'une divergence entre deux factures, dans les droits des deux unités."""

from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Any, Protocol

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from pydantic import BaseModel, ConfigDict, Field

from intendant.documents.application.extraction import document_reference_matches
from intendant.documents.application.supplier_index import pieces_with_ids, supplier_entry
from intendant.documents.application.validation import DocumentValidation, KindLookup
from intendant.documents.domain.document_type import DocumentType
from intendant.documents.domain.supplier_context import (
    SupplierDecision,
    SupplierObservation,
    SupplierReviewDetail,
    supplier_review_version,
)
from intendant.organisation.public import OrganisationError
from intendant.socle.identite.public import Identity
from intendant.socle.orchestration.public import OrchestrationError, RunData

PIECE_ID_PATTERN = r"^document_recu-[0-9a-f]{32}(--[0-9a-f]{32})?$"
PiecePath = Annotated[str, Path(pattern=PIECE_ID_PATTERN)]
InspectSupplierRun = Callable[[str, set[str]], RunData | None]


class SupplierReviewStore(Protocol):
    def decisions(self, versions: tuple[str, ...]) -> dict[str, SupplierDecision]: ...
    def record_decision(self, decision: SupplierDecision) -> SupplierDecision: ...


class SupplierReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: str = Field(pattern=r"^[0-9a-f]{64}$")
    piece_retenue: str = Field(pattern=PIECE_ID_PATTERN)
    motif: str = Field(min_length=1, max_length=500)


@dataclass(frozen=True, slots=True)
class SupplierTarget:
    observation: SupplierObservation
    kind: DocumentType
    data: Mapping[str, Any]


def supplier_target(
    identifier: str, units: set[str], inspect_run: InspectSupplierRun, kind_for: KindLookup | None
) -> SupplierTarget | None:
    if not units or kind_for is None:
        return None
    run = inspect_run(identifier.partition("--")[0], units)
    if (
        run is None
        or run.org_unit not in units
        or not document_reference_matches(run.org_unit, run.inputs)
    ):
        return None
    for piece_id, data in pieces_with_ids(run):
        if piece_id == identifier:
            kind = kind_for(run.org_unit, data)
            value = supplier_entry(run, piece_id, data)
            if kind is not None and kind.canonical == "facture" and value is not None:
                return SupplierTarget(value.observation, kind, data)
    return None


@dataclass(frozen=True, slots=True)
class SupplierReviewAccess:
    inspect_run: InspectSupplierRun
    readable_units: Callable[[str], set[str]]
    validation: DocumentValidation
    store: SupplierReviewStore
    lock: Callable[[tuple[str, ...]], AbstractContextManager[None]]
    paused: Callable[[str], bool]

    def read(self, piece_id: str, source_id: str, user: Identity) -> SupplierReviewDetail:
        units = self.readable_units(user.user_name)
        lookup = self.validation.request_kind_lookup()
        first = supplier_target(piece_id, units, self.inspect_run, lookup)
        second = supplier_target(source_id, units, self.inspect_run, lookup)
        if first is None or second is None:
            raise _unavailable()
        version = supplier_review_version(first.observation, second.observation)
        if version is None:
            raise _unavailable()
        return SupplierReviewDetail(
            version,
            all(
                self.validation.can_review(item.kind, item.data, user.roles)
                for item in (first, second)
            ),
            (first.observation, second.observation),
            self.store.decisions((version,)).get(version),
        )

    def decide(
        self, piece_id: str, source_id: str, user: Identity, body: SupplierReviewInput
    ) -> SupplierDecision:
        if not user.roles:
            raise _unavailable()
        units = self.readable_units(user.user_name)
        if not units:
            raise _unavailable()
        run_ids = tuple(sorted({piece.partition("--")[0] for piece in (piece_id, source_id)}))
        with self.lock(run_ids):
            review = self.read(piece_id, source_id, user)
            if not review.modifiable:
                raise _unavailable()
            if any(self.paused(value.source.uo) for value in review.sources):
                raise HTTPException(423, "La validation est suspendue dans une unité concernée.")
            return self._record(review, user, body)

    def _record(
        self, review: SupplierReviewDetail, user: Identity, body: SupplierReviewInput
    ) -> SupplierDecision:
        if body.version != review.version:
            raise HTTPException(409, "Les factures sources ont changé. Relisez la divergence.")
        chosen = next(
            (value for value in review.sources if value.source.piece_id == body.piece_retenue), None
        )
        reason = body.motif.strip()
        if chosen is None or not reason:
            raise HTTPException(422, "Choisissez une facture source et indiquez un motif.")
        result = self.store.record_decision(
            SupplierDecision(
                review.version,
                chosen.source.piece_id,
                chosen.nom,
                reason,
                user.actor,
                datetime.now(UTC),
                tuple(sorted(review.sources, key=lambda value: value.source.piece_id)),
            )
        )
        if (result.piece_retenue, result.motif, result.acteur) != (
            body.piece_retenue,
            reason,
            user.actor,
        ):
            raise HTTPException(409, "Cette divergence a déjà été tranchée.")
        return result


def build_supplier_review_router(
    identity: Callable[..., Identity], access: SupplierReviewAccess
) -> APIRouter:
    router = APIRouter(prefix="/v1/pieces-recues", tags=["documents"])
    review_path = "/{piece_id}/contexte-fournisseur/revues/{source_id}"

    @router.get(review_path, operation_id="lireRevueNomFournisseur")
    def detail(
        piece_id: PiecePath,
        source_id: PiecePath,
        user: Annotated[Identity, Depends(identity)],
        response: Response,
    ) -> SupplierReviewDetail:
        response.headers["Cache-Control"] = "no-store"
        try:
            return access.read(piece_id, source_id, user)
        except (OrganisationError, OrchestrationError, OSError):
            raise HTTPException(503, "Revue fournisseur temporairement indisponible.") from None

    @router.post(review_path, operation_id="deciderNomFournisseur")
    def decision(
        piece_id: PiecePath,
        source_id: PiecePath,
        user: Annotated[Identity, Depends(identity)],
        body: SupplierReviewInput,
        response: Response,
    ) -> SupplierDecision:
        response.headers["Cache-Control"] = "no-store"
        try:
            return access.decide(piece_id, source_id, user, body)
        except (OrganisationError, OrchestrationError, OSError):
            raise HTTPException(503, "Revue fournisseur temporairement indisponible.") from None

    return router


def _unavailable() -> HTTPException:
    return HTTPException(404, "Revue fournisseur indisponible.")
