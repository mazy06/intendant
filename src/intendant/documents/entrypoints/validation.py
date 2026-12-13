"""File et décisions de validation, soumises au périmètre et au rôle du compte."""

from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from pydantic import BaseModel, ConfigDict, Field, JsonValue

from intendant.documents.application.controls import CONTROLS_REVIEW_STEP, VALIDATION_WAIT_STEP
from intendant.documents.application.ingestion import DOCUMENT_WORKFLOW
from intendant.documents.application.validation import (
    DocumentValidation,
    HumanDecision,
    InvalidReviewError,
    ReviewConflictError,
    ReviewSubmission,
    pending_pieces,
)
from intendant.documents.domain.document_type import DocumentType
from intendant.documents.entrypoints.http import SCOPE_DESCRIPTION, PlagePdf, within_scope
from intendant.organisation.public import OrganisationError
from intendant.socle.audit.public import AuditLogError
from intendant.socle.identite.public import Identity
from intendant.socle.orchestration.public import OrchestrationError, RunInspection, WorkflowServices

_REVIEW_STEPS = {VALIDATION_WAIT_STEP, CONTROLS_REVIEW_STEP}
_PAGE_SIZE = 30
_BATCH = 64
ReviewId = Annotated[str, Path(pattern=r"^document_recu-[0-9a-f]{32}(--[0-9a-f]{32})?$")]


class ValidationPiece(BaseModel):
    id: str
    uo: str
    reference: str
    type_document: str
    motifs: list[str]
    confiance: float | None
    version: int


class ValidationFilters(BaseModel):
    unites: list[str]
    motifs: list[str]


class ValidationQueue(BaseModel):
    pieces: list[ValidationPiece]
    page_suivante: bool
    total_pieces: int
    total_pages: int
    filtres: ValidationFilters | None = None


class _QueueQuery(BaseModel):
    page: int = Field(default=1, ge=1)
    reference: str = Field(default="", max_length=256)
    uo: str = Field(default="", max_length=256)
    perimetre: str = Field(default="", max_length=256, description=SCOPE_DESCRIPTION)
    motif: str = Field(default="", max_length=128)
    inclure_filtres: bool = False


class ValidationZone(BaseModel):
    page: int
    boite: list[float]
    unite: str | None = None


class ValidationProof(BaseModel):
    confiance: float | None = None
    origine: str | None = None
    zones: list[ValidationZone]


class ValidationDetail(ValidationPiece):
    type_mime: str
    plage_pdf: PlagePdf | None = None
    seuil: float
    champs: dict[str, JsonValue]
    champs_modifiables: list[str]
    preuves: dict[str, ValidationProof]


class ValidationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(strict=True, ge=1)
    decision: HumanDecision
    corrections: dict[str, JsonValue] = Field(default_factory=dict, max_length=50)
    motif: str | None = Field(default=None, max_length=500)


class ValidationResult(BaseModel):
    version: int
    statut: str


@dataclass(frozen=True, slots=True)
class _Target:
    run: RunInspection
    piece: Mapping[str, Any]
    kind: DocumentType


@dataclass(frozen=True, slots=True)
class _Access:
    workflows: Callable[[], WorkflowServices]
    units: Callable[[str], set[str]]
    validation: DocumentValidation
    paused: Callable[[str], bool] | None

    @contextmanager
    def open(self, user: Identity) -> Iterator[tuple[WorkflowServices, set[str]]]:
        try:
            units = self.units(user.user_name) if user.roles else set()
            workflows = self.workflows()
            try:
                yield workflows, units
            finally:
                workflows.close()
        except (OrganisationError, OrchestrationError, AuditLogError, OSError):
            raise HTTPException(503, "Service de validation indisponible.") from None

    def queue(
        self,
        workflows: WorkflowServices,
        units: set[str],
        roles: frozenset[str],
        query: _QueueQuery,
    ) -> ValidationQueue:
        units = within_scope(units, query.perimetre)
        if query.uo and not query.inclure_filtres:
            units = units.intersection({query.uo})
        reference = query.reference.strip().casefold()
        start = (query.page - 1) * _PAGE_SIZE
        end = start + _PAGE_SIZE
        total = 0
        available_units: set[str] = set()
        available_reasons: set[str] = set()
        visible: list[ValidationPiece] = []
        for piece in self.reviewable(workflows, units, roles):
            if query.inclure_filtres:
                available_units.add(piece.uo)
                available_reasons.update(piece.motifs)
            if (
                (query.uo and piece.uo != query.uo)
                or (query.motif and query.motif not in piece.motifs)
                or (reference and reference not in piece.reference.casefold())
            ):
                continue
            if start <= total < end:
                visible.append(piece)
            total += 1
        total_pages = (total + _PAGE_SIZE - 1) // _PAGE_SIZE
        return ValidationQueue(
            pieces=visible,
            page_suivante=query.page < total_pages,
            total_pieces=total,
            total_pages=total_pages,
            filtres=ValidationFilters(
                unites=sorted(available_units), motifs=sorted(available_reasons)
            )
            if query.inclure_filtres
            else None,
        )

    def reviewable(
        self, workflows: WorkflowServices, units: set[str], roles: frozenset[str]
    ) -> Iterator[ValidationPiece]:
        kind_for = self.validation.request_kind_lookup()
        cursor = 0
        while units:
            runs = workflows.inspect_runs(DOCUMENT_WORKFLOW, units, cursor, _BATCH)
            for run in runs:
                if not run.waiting or run.step not in _REVIEW_STEPS:
                    continue
                for piece in pending_pieces(run.data):
                    kind = kind_for(run.org_unit, piece)
                    if self.validation.can_review(kind, piece, roles):
                        yield _summary(run, piece)
            if len(runs) < _BATCH:
                break
            cursor += len(runs)

    def target(
        self, workflows: WorkflowServices, piece_id: str, units: set[str], user: Identity
    ) -> _Target:
        run_id, _, child = piece_id.partition("--")
        run = workflows.inspect_run(DOCUMENT_WORKFLOW, run_id, units) if units else None
        if run is None:
            raise _unavailable()
        parts = run.data.get("pieces", [run.data])
        piece = next((p for p in parts if p.get("id", "") == child), None)
        if piece is None or "validation" not in piece:
            raise _unavailable()
        kind = self.validation.kind_for(run.org_unit, piece)
        if kind is None or not self.validation.can_review(kind, piece, user.roles):
            raise _unavailable()
        return _Target(run, piece, kind)

    def submit(
        self, workflows: WorkflowServices, target: _Target, user: Identity, body: ValidationInput
    ) -> ValidationResult:
        run, piece, kind = target.run, target.piece, target.kind
        if not run.waiting or run.step not in _REVIEW_STEPS:
            raise HTTPException(409, "Cette pièce a déjà été traitée.")
        if self.paused is not None and self.paused(run.org_unit):
            raise HTTPException(423, "La validation est suspendue pour cette unité.")
        request = ReviewSubmission(body.version, body.decision, body.corrections, body.motif)
        try:
            updated = self.validation.review(piece, kind, request, user.actor)
        except InvalidReviewError as error:
            raise HTTPException(422, str(error)) from None
        except ReviewConflictError as error:
            raise HTTPException(409, str(error)) from None
        if body.decision == "valider" and not self.validation.can_review(kind, updated, user.roles):
            raise HTTPException(403, "Le montant corrigé requiert un rôle de validation habilité.")
        data = _updated_run(run.data, piece, updated)
        outcome = _outcome(data)
        state = updated["validation"]
        self.validation.audit(
            user.actor, run.org_unit, _piece_id(run, piece), state["statut"], state["version"]
        )
        workflows.resume_review(run.run_id, data, outcome)
        return ValidationResult(statut=state["statut"], version=state["version"])


def build_validation_router(
    identity: Callable[..., Identity],
    workflows: Callable[[], WorkflowServices],
    readable_units: Callable[[str], set[str]],
    validation: DocumentValidation,
    *,
    paused: Callable[[str], bool] | None = None,
) -> APIRouter:
    router = APIRouter(prefix="/v1/validations", tags=["validations"])
    access = _Access(workflows, readable_units, validation, paused)

    @router.get("", operation_id="listerValidations")
    def queue(
        user: Annotated[Identity, Depends(identity)],
        response: Response,
        query: Annotated[_QueueQuery, Query()],
    ) -> ValidationQueue:
        response.headers["Cache-Control"] = "no-store"
        with access.open(user) as (session, units):
            return access.queue(session, units, user.roles, query)

    @router.get("/{piece_id}", operation_id="lireValidation")
    def detail(
        user: Annotated[Identity, Depends(identity)],
        piece_id: ReviewId,
        response: Response,
    ) -> ValidationDetail:
        response.headers["Cache-Control"] = "no-store"
        with access.open(user) as (session, units):
            target = access.target(session, piece_id, units, user)
            if not target.run.waiting or target.piece["validation"]["statut"] != "en_attente":
                raise _unavailable()
            piece = target.piece
            return ValidationDetail(
                **_summary(target.run, piece).model_dump(),
                type_mime=target.run.inputs["type_mime"],
                plage_pdf=PlagePdf(debut=piece["debut"], fin=piece["fin"])
                if "id" in piece
                else None,
                seuil=piece["validation"]["seuil"],
                champs=piece.get("champs", {}),
                champs_modifiables=list(target.kind.fields.get("properties", {})),
                preuves=piece.get("preuves", {}),
            )

    @router.post("/{piece_id}/decision", operation_id="deciderValidation")
    def decision(
        user: Annotated[Identity, Depends(identity)],
        piece_id: ReviewId,
        body: ValidationInput,
        response: Response,
    ) -> ValidationResult:
        response.headers["Cache-Control"] = "no-store"
        with access.open(user) as (session, units):
            if not units:
                raise _unavailable()
            with session.lock(piece_id.partition("--")[0]):
                target = access.target(session, piece_id, units, user)
                return access.submit(session, target, user, body)

    return router


def _unavailable() -> HTTPException:
    return HTTPException(404, "Pièce indisponible pour la validation.")


def _piece_id(run: RunInspection, piece: Mapping[str, Any]) -> str:
    return f"{run.run_id}--{piece['id']}" if "id" in piece else run.run_id


def _summary(run: RunInspection, piece: Mapping[str, Any]) -> ValidationPiece:
    state = piece["validation"]
    reference = piece.get("champs", {}).get("numero")
    return ValidationPiece(
        id=_piece_id(run, piece),
        uo=run.org_unit,
        reference=reference
        if isinstance(reference, str) and reference
        else run.inputs["empreinte"][:12],
        type_document=piece["type"],
        motifs=state["motifs"],
        confiance=state["confiance"],
        version=state["version"],
    )


def _updated_run(
    run: Mapping[str, Any], before: Mapping[str, Any], after: dict[str, Any]
) -> dict[str, Any]:
    if "pieces" in run:
        return {**run, "pieces": [after if p["id"] == before["id"] else p for p in run["pieces"]]}
    return after


def _outcome(data: Mapping[str, Any]) -> str | None:
    if pending_pieces(data):
        return None
    if all(p["validation"]["statut"] == "rejetee" for p in data.get("pieces", [data])):
        return "rejete"
    return "approuve"
