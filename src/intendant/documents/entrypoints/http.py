"""Consultation des métadonnées des pièces admises dans les UO de l'utilisateur."""

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import islice
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from pydantic import BaseModel, Field

from intendant.documents.application.controls import (
    CONTROLS_REVIEW_STEP,
    CONTROLS_STEP,
    VALIDATION_WAIT_STEP,
)
from intendant.documents.application.draft_requests import DraftRequest
from intendant.documents.application.drafts import DRAFT_STEP
from intendant.documents.application.einvoice import CONTROLS_WAIT_STEP, EINVOICE_STEP
from intendant.documents.application.extraction import (
    EXTRACTION_STEP,
    LOT_REVIEW_STEP,
    document_reference_matches,
)
from intendant.documents.application.ingestion import GOVERNANCE_WAIT_PREFIX, RECORD_STEP, WAIT_STEP
from intendant.documents.application.supplier_index import (
    SupplierQuery,
    supplier_entries,
)
from intendant.documents.application.supplier_index import (
    lot_pieces as _lot_pieces,
)
from intendant.documents.application.supplier_index import (
    piece_id as _piece_id,
)
from intendant.documents.application.supplier_index import (
    piece_reference as _piece_reference,
)
from intendant.documents.application.validation import (
    DECISION_STEP,
    DocumentValidation,
    KindLookup,
    pending_pieces,
)
from intendant.documents.domain.ingestion import Mime, detect_mime, fingerprint
from intendant.documents.domain.pdf_lot import LOT_AMBIGU
from intendant.documents.domain.supplier_context import (
    SupplierContext,
    SupplierDecision,
    SupplierObservation,
    supplier_context,
    supplier_review_version,
)
from intendant.documents.entrypoints.supplier_review import (
    PIECE_ID_PATTERN as PIECE_ID_PATTERN,  # noqa: PLC0414 (réexport pour les autres routes)
)
from intendant.documents.entrypoints.supplier_review import supplier_target
from intendant.organisation.public import OrganisationError
from intendant.socle.audit.public import AuditEvent, CorruptRecord
from intendant.socle.identite.public import Identity
from intendant.socle.orchestration.public import OrchestrationError, RunData, RunInspection

PAGE_SIZE = 30
_SCAN_SIZE = 64
DraftStatus = Callable[[RunInspection, Identity, str, KindLookup | None], DraftRequest | None]
SupplierPieceId = Annotated[str, Field(pattern=PIECE_ID_PATTERN)]
_MAX_SUPPLIER_SOURCES = 10
_SUPPLIER_PAGE_SIZE = 20
SupplierLookup = Callable[[SupplierQuery], tuple[SupplierObservation, ...]]
SupplierDecisions = Callable[[tuple[str, ...]], Mapping[str, SupplierDecision]]
DocumentStatus = Literal[
    "en_cours",
    "attente_extraction",
    "attente_controles",
    "attente_validation",
    "a_revoir",
    "termine",
    "rejete",
    "arrete",
    "echec",
]
_DECISIONS: dict[str, DocumentStatus] = {
    "approuve": "termine",
    "approuve_auto": "termine",
    "rejete": "rejete",
}
_PIECE_DECISIONS: dict[str, DocumentStatus] = {
    "automatique": "termine",
    "validee": "termine",
    "corrigee": "termine",
    "rejetee": "rejete",
}
ValidationStatus = Literal["en_attente", "automatique", "validee", "corrigee", "rejetee"]
_WAITING_STATUSES: dict[str | None, DocumentStatus] = {
    CONTROLS_WAIT_STEP: "attente_controles",
    CONTROLS_REVIEW_STEP: "a_revoir",
    VALIDATION_WAIT_STEP: "attente_validation",
    LOT_REVIEW_STEP: "a_revoir",
}
StepStatus = Literal[
    "terminee", "en_attente", "en_cours", "bloquee", "a_venir", "non_requise", "non_executee"
]
_ACTIVE_STATES: dict[DocumentStatus, StepStatus] = {
    "echec": "bloquee",
    "en_cours": "en_cours",
    "a_revoir": "bloquee",
}
_STEP_LABELS = {
    RECORD_STEP: "Enregistrement de la pièce",
    EINVOICE_STEP: "Lecture électronique",
    EXTRACTION_STEP: "Extraction des données",
    CONTROLS_STEP: "Contrôles métier",
}
_CONTROL_REASONS = {
    "ecart_totaux": "Les montants HT, TVA et TTC sont incohérents.",
    "montants_invalides": "Certains montants sont manquants ou invalides.",
    "siren_invalide": "Le SIREN du fournisseur est invalide.",
    "siret_invalide": "Le SIRET du fournisseur doit être vérifié.",
    "tva_invalide": "Le numéro de TVA intracommunautaire doit être vérifié.",
    "iban_invalide": "Le format ou la clé de l'IBAN est invalide.",
    "date_implausible": "La date de la pièce doit être vérifiée.",
    "echeance_implausible": "La date d'échéance doit être vérifiée.",
    "echeance_avant_date": "L'échéance précède la date de la pièce.",
    "doublon_probable": "Une pièce de ce fournisseur a une référence et un montant similaires.",
    "index_doublons_indisponible": "Le contrôle des doublons est momentanément indisponible.",
    "cle_doublon_incomplete": "Le contrôle des doublons manque d'informations fiables.",
    "fournisseur_inconnu": "Le fournisseur n'a pas été rapproché du référentiel de cette unité.",
    "changement_iban": "L'IBAN de la pièce diffère de l'IBAN de référence du fournisseur.",
    "incoherence_pdf_xml": "Les données du PDF et du XML de la facture diffèrent.",
    "schema_invalide": "Des champs de la pièce ne respectent pas le schéma de cette unité.",
}
_REASONS = {
    LOT_AMBIGU: "Les limites entre les pièces du PDF doivent être vérifiées.",
    "xml_non_sur": "Le XML a été refusé à la lecture par les règles de sécurité.",
    "reference_invalide": "La référence de stockage de la pièce est invalide.",
    "stockage_indisponible": "La pièce n'a pas pu être lue dans le stockage.",
    "catalogue_indisponible": "Le catalogue de documents est indisponible.",
    "classification_invalide": "La classification de la pièce n'a pas pu être confirmée.",
    "piece_unique_non_etablie": "La présence d'une seule pièce dans le fichier reste à confirmer.",
    "type_inconnu": "Aucun type de document compatible n'a été identifié.",
    "reponse_invalide": "Le résultat d'extraction est invalide.",
    "champs_invalides": "Les champs requis n'ont pas pu être justifiés à partir de la pièce.",
    "routage_refuse": "Aucun modèle autorisé pour cette extraction dans l'unité.",
    "budget_refuse": "Le budget disponible ne permet pas cette extraction.",
    "fournisseur_indisponible": "Le service d'extraction est indisponible.",
    "entree_llm_hors_borne": "Le document dépasse la taille admise par le service d'extraction.",
    "ocr_delai_depasse": "La lecture du scan a dépassé le délai prévu.",
    "ocr_hors_borne": "Le scan dépasse les limites de lecture de la pièce.",
    "ocr_indisponible": "Le moteur local de lecture des scans est indisponible.",
    "ocr_sans_texte": "Aucun texte lisible n'a été détecté sur une page scannée.",
    "ocr_sortie_invalide": "Les positions lues sur le scan n'ont pas pu être vérifiées.",
    "sans_source_visuelle": "La pièce ne fournit ni PDF ni image pour compléter l'extraction.",
    "image_illisible": "L'image d'origine n'a pas pu être décodée.",
    "image_animee": "Les images animées ne sont pas prises en charge pour l'extraction.",
}
_FILE_FORMATS = {
    Mime.PDF: ("pdf", "application/pdf"),
    Mime.XML: ("xml", "text/plain"),
    Mime.PNG: ("png", "image/png"),
    Mime.JPEG: ("jpg", "image/jpeg"),
    Mime.TIFF: ("tiff", "application/octet-stream"),
}


class EtapePiece(BaseModel):
    code: str
    libelle: str
    statut: StepStatus


class PlagePdf(BaseModel):
    debut: int
    fin: int


class ControlePiece(BaseModel):
    code: str
    statut: Literal["conforme", "anomalie", "indisponible", "non_applicable"]
    motif: str | None = None


class ActionErpPiece(BaseModel):
    statut: Literal["brouillon_cree", "csv_exporte", "a_reprendre"]
    destination: Literal["odoo", "erpnext", "csv"] | None = None
    reference: str | None = None
    lien: str | None = None


DraftLink = Callable[[str, str, str], str | None]


class PieceRecue(BaseModel):
    id: str
    uo: str
    source: str
    reference: str
    type_mime: str
    type_document: str | None
    statut: DocumentStatus
    etapes: list[EtapePiece]
    motif: str | None
    plage_pdf: PlagePdf | None = None
    controles: list[ControlePiece] = Field(default_factory=list)
    validation: ValidationStatus | None = None
    validation_accessible: bool = False
    memoire_fournisseur: bool = False
    action_erp: ActionErpPiece | None = None
    demande_brouillon: DraftRequest | None = None


class PiecesRecues(BaseModel):
    pieces: list[PieceRecue]
    page_suivante: bool
    unites: list[str] = Field(default_factory=list)


SCOPE_DESCRIPTION = (
    "UO choisie dans la barre latérale : la liste couvre cette UO et ses sous-unités"
)


def within_scope(units: set[str], scope: str) -> set[str]:
    """Restreint `units` à l'UO `scope` et à ses descendantes ; jamais d'élargissement.

    Une chaîne vide couvre tout le périmètre du compte. Complexité : O(n) pour n UO.
    """
    if not scope:
        return units
    return {unit for unit in units if unit == scope or unit.startswith(f"{scope}/")}


class _PiecesQuery(BaseModel):
    page: int = Field(default=1, ge=1)
    piece_id: str | None = Field(default=None, pattern=PIECE_ID_PATTERN)
    uo: str = Field(default="", max_length=256)
    perimetre: str = Field(default="", max_length=256, description=SCOPE_DESCRIPTION)
    reference: str = Field(default="", max_length=256)
    statut: DocumentStatus | None = None

    def matches(self, reference: str, status: DocumentStatus) -> bool:
        return (self.statut is None or status == self.statut) and (
            self.reference.strip().casefold() in reference.casefold()
        )


class InvoiceResult(BaseModel):
    id: str
    reference: str
    uo: str
    statut: DocumentStatus
    validation: ValidationStatus | None = None
    controles: list[ControlePiece] = Field(default_factory=list)


class InvoiceSearch(BaseModel):
    pieces: list[InvoiceResult]
    total_pieces: int
    page_suivante: bool


@dataclass(frozen=True, slots=True)
class InvoiceReads:
    """Projection minimale des factures, avec les références et statuts de Pièces reçues."""

    readable_units: Callable[[str], set[str]]
    inspect_runs: Callable[[set[str], int, int], list[RunInspection]]
    inspect_run: Callable[[str, set[str]], RunInspection | None]
    validation: DocumentValidation
    paused: Callable[[str, str], bool] | None = None

    def search(self, user: Identity, reference: str, page: int) -> InvoiceSearch:
        units = self._available(user, "rechercher_factures")
        query = _PiecesQuery(page=page, reference=reference)
        start = (page - 1) * PAGE_SIZE
        end = start + PAGE_SIZE
        total = 0
        visible: list[InvoiceResult] = []
        for run in _inspect_batches(units, self.inspect_runs):
            for invoice in self._invoices(run):
                if query.matches(invoice.reference, invoice.statut):
                    if start <= total < end:
                        visible.append(invoice)
                    total += 1
        return InvoiceSearch(pieces=visible, total_pieces=total, page_suivante=total > end)

    def read(self, user: Identity, piece_id: str) -> InvoiceResult | None:
        units = self._available(user, "lire_facture")
        run = self.inspect_run(piece_id.partition("--")[0], units) if units else None
        if run is None or not document_reference_matches(run.org_unit, run.inputs):
            return None
        return next((invoice for invoice in self._invoices(run) if invoice.id == piece_id), None)

    def _available(self, user: Identity, tool: str) -> set[str]:
        units = self.readable_units(user.user_name)
        paused = self.paused
        return {unit for unit in units if not paused(unit, tool)} if paused else units

    def _invoices(self, run: RunInspection) -> Iterable[InvoiceResult]:
        for part in _parts(run):
            data = run.data if part is None else part
            kind = self.validation.kind_for(run.org_unit, data)
            if kind is not None and kind.canonical == "facture":
                yield InvoiceResult(
                    id=_piece_id(run, part),
                    uo=run.org_unit,
                    reference=_piece_reference(run, data),
                    statut=_piece_status(run, data),
                    validation=data.get("validation", {}).get("statut"),
                    controles=_control_results(data),
                )


def build_documents_router(  # noqa: PLR0913 (dépendances des routes injectées)
    identity: Callable[..., Identity],
    readable_units: Callable[[str], set[str]],
    inspect_runs: Callable[[set[str], int, int], list[RunInspection]],
    audit_records: Callable[[], Iterable[AuditEvent | CorruptRecord]],
    *,
    inspect_run: Callable[[str, set[str]], RunInspection | None],
    read_file: Callable[[str], bytes],
    draft_link: DraftLink | None = None,
    validation: DocumentValidation | None = None,
    draft_status: DraftStatus | None = None,
    supplier_lookup: SupplierLookup | None = None,
    supplier_decisions: SupplierDecisions | None = None,
) -> APIRouter:
    router = APIRouter(prefix="/v1", tags=["documents"])

    @router.get(
        "/pieces-recues",
        operation_id="listerPiecesRecues",
        summary="Pièces reçues et état de traitement dans les UO consultables",
        responses={
            401: {"description": "Jeton absent ou invalide"},
            503: {"description": "Service indisponible"},
        },
    )
    def pieces_recues(
        user: Annotated[Identity, Depends(identity)],
        response: Response,
        query: Annotated[_PiecesQuery, Query()],
    ) -> PiecesRecues:
        response.headers["Cache-Control"] = "no-store"
        kind_for = validation.request_kind_lookup() if validation is not None else None
        try:
            units = within_scope(readable_units(user.user_name), query.perimetre)
            scope = units.intersection({query.uo}) if query.uo else units
            runs = _page_runs(query, scope, inspect_runs, inspect_run)
            batch = runs[:PAGE_SIZE]
            steps, refusals = _history(batch, audit_records()) if batch else ({}, {})
            pieces = [
                _attach_draft_status(piece, run, user, draft_status, kind_for)
                for run in batch
                for piece in _pieces(
                    run,
                    steps.get(run.run_id, {}),
                    refusals.get(_source_key(run)),
                    draft_link,
                    reviewable=_reviewable_ids(run, user.roles, validation, kind_for),
                )
                if (query.piece_id is None or piece.id == query.piece_id)
                and query.matches(piece.reference, piece.statut)
            ]
        except (OSError, OrganisationError, OrchestrationError):
            raise HTTPException(503, "consultation des pièces indisponible") from None
        return PiecesRecues(
            pieces=pieces,
            page_suivante=len(runs) > PAGE_SIZE,
            unites=sorted(units) if query.piece_id is None and query.page == 1 else [],
        )

    @router.get(
        "/pieces-recues/{piece_id}/original",
        operation_id="lirePieceOriginale",
        summary="Fichier d'origine d'une pièce reçue dans une UO consultable",
        response_class=Response,
        responses={
            200: {
                "content": {
                    "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
                }
            },
            401: {"description": "Jeton absent ou invalide"},
            404: {"description": "Pièce indisponible dans le périmètre du compte"},
            503: {"description": "Lecture du fichier indisponible"},
        },
    )
    def original(
        user: Annotated[Identity, Depends(identity)],
        piece_id: Annotated[str, Path(pattern=PIECE_ID_PATTERN)],
    ) -> Response:
        try:
            units = readable_units(user.user_name)
            run_id, _, reference = piece_id.partition("--")
            run = inspect_run(run_id, units) if units else None
            if run is None or not document_reference_matches(run.org_unit, run.inputs):
                raise HTTPException(404, "pièce indisponible")
            if reference and not any(p["id"] == reference for p in _lot_pieces(run)):
                raise HTTPException(404, "pièce indisponible")
            content = read_file(run.inputs["cle"])
        except KeyError:
            raise HTTPException(404, "pièce indisponible") from None
        except (OSError, OrganisationError, OrchestrationError):
            raise HTTPException(503, "lecture du fichier indisponible") from None
        return _original_response(run, content)

    router.include_router(
        _supplier_context_router(
            identity,
            readable_units,
            inspect_run,
            validation,
            supplier_lookup or (lambda query: _scan_supplier_index(query, inspect_runs)),
            decisions=supplier_decisions or (lambda _: {}),
        )
    )
    return router


def _supplier_context_router(  # noqa: PLR0913 (dépendances des routes injectées)
    identity: Callable[..., Identity],
    readable_units: Callable[[str], set[str]],
    inspect_run: Callable[[str, set[str]], RunInspection | None],
    validation: DocumentValidation | None,
    lookup: SupplierLookup,
    *,
    decisions: SupplierDecisions,
) -> APIRouter:
    router = APIRouter()

    @router.get(
        "/pieces-recues/{piece_id}/contexte-fournisseur",
        operation_id="lireContexteFournisseur",
        summary="Attributs fournisseur sourcés sur des factures approuvées et consultables",
        responses={
            401: {"description": "Jeton absent ou invalide"},
            404: {"description": "Contexte fournisseur indisponible"},
            503: {"description": "Service indisponible"},
        },
    )
    def contexte_fournisseur(
        piece_id: Annotated[str, Path(pattern=PIECE_ID_PATTERN)],
        user: Annotated[Identity, Depends(identity)],
        response: Response,
        sources: Annotated[
            list[SupplierPieceId] | None, Query(max_length=_MAX_SUPPLIER_SOURCES)
        ] = None,
        page: Annotated[int, Query(ge=1, le=10000)] = 1,
    ) -> SupplierContext:
        response.headers["Cache-Control"] = "no-store"
        kind_for = validation.request_kind_lookup() if validation is not None else None
        try:
            units = readable_units(user.user_name)
            anchor = _supplier_observation(piece_id, units, inspect_run, kind_for)
            if anchor is None or kind_for is None or validation is None:
                raise HTTPException(404, "Contexte fournisseur indisponible.")
            if sources is not None:
                candidates = tuple(
                    observation
                    for candidate in dict.fromkeys(sources)
                    if candidate != piece_id
                    and (
                        observation := _supplier_observation(
                            candidate, units, inspect_run, kind_for
                        )
                    )
                    is not None
                )
                return _supplier_page(anchor, candidates, decisions)
            candidates = lookup(
                SupplierQuery(
                    anchor.tva,
                    piece_id,
                    tuple(
                        (unit, kind)
                        for unit in sorted(units)
                        for kind in validation.invoice_types_for(unit)
                    ),
                    (page - 1) * _SUPPLIER_PAGE_SIZE,
                    _SUPPLIER_PAGE_SIZE + 1,
                )
            )
            return _supplier_page(anchor, candidates, decisions)
        except (OSError, OrganisationError, OrchestrationError):
            raise HTTPException(503, "Contexte fournisseur temporairement indisponible.") from None

    return router


def _supplier_page(
    anchor: SupplierObservation,
    candidates: tuple[SupplierObservation, ...],
    decisions: SupplierDecisions,
) -> SupplierContext:
    page = candidates[:_SUPPLIER_PAGE_SIZE]
    versions = tuple(
        version for value in page if (version := supplier_review_version(anchor, value)) is not None
    )
    return supplier_context(
        anchor,
        page,
        datetime.now(UTC),
        next_page=len(candidates) > _SUPPLIER_PAGE_SIZE,
        decisions=decisions(versions),
    )


def _page_runs(
    query: _PiecesQuery,
    units: set[str],
    inspect_runs: Callable[[set[str], int, int], list[RunInspection]],
    inspect_run: Callable[[str, set[str]], RunInspection | None],
) -> list[RunInspection]:
    if not units:
        return []
    if query.piece_id:
        run = inspect_run(query.piece_id.partition("--")[0], units)
        return [run] if run and document_reference_matches(run.org_unit, run.inputs) else []
    start = (query.page - 1) * PAGE_SIZE
    limit = PAGE_SIZE + 1
    if not (query.reference.strip() or query.statut):
        return inspect_runs(units, start, limit)

    matching_runs = _matching_runs(query, units, inspect_runs)
    remaining = (run for index, run in enumerate(matching_runs) if index >= start)
    return list(islice(remaining, limit))


def _matching_runs(
    query: _PiecesQuery,
    units: set[str],
    inspect_runs: Callable[[set[str], int, int], list[RunInspection]],
) -> Iterable[RunInspection]:
    for run in _inspect_batches(units, inspect_runs):
        if any(
            query.matches(_piece_reference(run, data), _piece_status(run, data))
            for data in (run.data if part is None else part for part in _parts(run))
        ):
            yield run


def _inspect_batches(
    units: set[str], inspect_runs: Callable[[set[str], int, int], list[RunInspection]]
) -> Iterable[RunInspection]:
    offset = 0
    while units and (batch := inspect_runs(units, offset, _SCAN_SIZE)):
        yield from batch
        if len(batch) < _SCAN_SIZE:
            break
        offset += len(batch)


def _reviewable_ids(
    run: RunInspection,
    roles: frozenset[str],
    validation: DocumentValidation | None,
    kind_for: KindLookup | None,
) -> set[str]:
    if not validation or kind_for is None or not roles or not run.waiting:
        return set()
    if run.step not in {CONTROLS_REVIEW_STEP, VALIDATION_WAIT_STEP}:
        return set()
    return {
        f"{run.run_id}--{piece['id']}" if "id" in piece else run.run_id
        for piece in pending_pieces(run.data)
        if validation.can_review(kind_for(run.org_unit, piece), piece, roles)
    }


def _original_response(run: RunInspection, content: bytes) -> Response:
    digest = run.inputs["empreinte"]
    mime = detect_mime(content)
    if mime is None or mime != run.inputs["type_mime"] or fingerprint(content) != digest:
        raise HTTPException(503, "fichier original indisponible")
    extension, media_type = _FILE_FORMATS[mime]
    disposition = "attachment" if mime is Mime.TIFF else "inline"
    return Response(
        content,
        media_type=media_type,
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'{disposition}; filename="piece-{digest[:12]}.{extension}"',
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _source_key(run: RunInspection) -> tuple[str, str]:
    return run.org_unit, f"{run.inputs['source']}/{run.inputs['empreinte']}"


def _history(
    runs: Sequence[RunInspection], records: Iterable[AuditEvent | CorruptRecord]
) -> tuple[dict[str, dict[str, str]], dict[tuple[str, str], str]]:
    units = {run.run_id: run.org_unit for run in runs}
    sources = {_source_key(run) for run in runs}
    steps: dict[str, dict[str, str]] = {}
    refusals: dict[tuple[str, str], str] = {}
    for event in records:
        if not isinstance(event, AuditEvent):
            continue
        if event.action == "workflow.step":
            run_id, _, step = event.resource.partition("/")
            if units.get(run_id) == event.org_unit:
                steps.setdefault(run_id, {})[step] = event.outcome
        elif event.product == "documents" and event.action == "documents.lecture.refuse":
            key = (event.org_unit, event.resource)
            if key in sources:
                refusals[key] = event.outcome
    return steps, refusals


def _parts(run: RunData) -> Sequence[Mapping[str, Any] | None]:
    return _lot_pieces(run) or (None,)


def _attach_draft_status(
    piece: PieceRecue,
    run: RunInspection,
    user: Identity,
    read: DraftStatus | None,
    kind_for: KindLookup | None,
) -> PieceRecue:
    if read is not None:
        piece.demande_brouillon = read(run, user, piece.id, kind_for)
    return piece


def _pieces(
    run: RunInspection,
    history: Mapping[str, str],
    refusal: str | None,
    draft_link: DraftLink | None,
    *,
    reviewable: set[str],
) -> list[PieceRecue]:
    pieces = [_piece(run, history, refusal, draft_link, part=part) for part in _parts(run)]
    for piece in pieces:
        piece.validation_accessible = piece.id in reviewable
    return pieces


def _supplier_observation(
    piece_id: str,
    units: set[str],
    inspect_run: Callable[[str, set[str]], RunInspection | None],
    kind_for: KindLookup | None,
) -> SupplierObservation | None:
    target = supplier_target(piece_id, units, inspect_run, kind_for)
    return target.observation if target else None


def _scan_supplier_index(
    query: SupplierQuery,
    inspect_runs: Callable[[set[str], int, int], list[RunInspection]],
) -> tuple[SupplierObservation, ...]:
    scopes = set(query.scopes)
    units = {unit for unit, _ in scopes}
    matching = (
        entry.observation
        for run in _inspect_batches(units, inspect_runs)
        for entry in supplier_entries(run)
        if (entry.observation.source.uo, entry.kind) in scopes
        and entry.observation.source.piece_id != query.excluded_piece
        and entry.observation.tva == query.tax
    )
    return tuple(islice(matching, query.offset, query.offset + query.limit))


def _piece_status(run: RunInspection, data: Mapping[str, Any]) -> DocumentStatus:
    if data.get(DRAFT_STEP, {}).get("statut") == "a_reprendre":
        return "echec"
    validation = data.get("validation", {}).get("statut")
    status = _PIECE_DECISIONS.get(validation, _status(run))
    if (
        status == "a_revoir"
        and run.step == CONTROLS_REVIEW_STEP
        and data.get("bilan_controles") == "conforme"
    ):
        return "attente_validation"
    return status


def _piece(
    run: RunInspection,
    history: Mapping[str, str],
    refusal: str | None,
    draft_link: DraftLink | None,
    *,
    part: Mapping[str, Any] | None = None,
) -> PieceRecue:
    data = part if part is not None else run.data
    kind = data.get("type")
    validation = data.get("validation", {}).get("statut")
    status = _piece_status(run, data)
    steps = [
        EtapePiece(code=step, libelle=label, statut=_step_status(step, run, history, status))
        for step, label in _STEP_LABELS.items()
    ]
    if validation is not None or _governance_step(run) == DECISION_STEP:
        steps.append(
            EtapePiece(
                code=DECISION_STEP,
                libelle="Validation",
                statut="en_attente" if validation in (None, "en_attente") else "terminee",
            )
        )
    action = _erp_action(data.get(DRAFT_STEP, {}), run.org_unit, draft_link)
    if action:
        steps.append(
            EtapePiece(
                code=DRAFT_STEP,
                libelle={
                    "brouillon_cree": "Brouillon ERP",
                    "csv_exporte": "Export CSV",
                }.get(action.statut, "Envoi du brouillon ou export"),
                statut="bloquee" if action.statut == "a_reprendre" else "terminee",
            )
        )
    return PieceRecue(
        id=_piece_id(run, part),
        uo=run.org_unit,
        source=run.inputs["source"],
        reference=_piece_reference(run, data),
        type_mime=run.inputs["type_mime"],
        type_document=kind if isinstance(kind, str) else None,
        statut=status,
        etapes=steps,
        motif=(
            _draft_retry_reason(data.get(DRAFT_STEP, {}))
            if action and action.statut == "a_reprendre"
            else _reason(run, status, history, refusal, data)
        ),
        plage_pdf=PlagePdf(debut=part["debut"], fin=part["fin"]) if part else None,
        controles=_control_results(data),
        validation=validation,
        memoire_fournisseur=bool(data.get("references_memoire_fournisseur")),
        action_erp=action,
    )


def _control_results(data: Mapping[str, Any]) -> list[ControlePiece]:
    return [
        ControlePiece(
            code=row["code"], statut=row["statut"], motif=_CONTROL_REASONS.get(row.get("motif"))
        )
        for row in data.get("controles", ())
    ]


def _erp_action(
    action: Mapping[str, Any], unit: str, draft_link: DraftLink | None
) -> ActionErpPiece | None:
    status = action.get("statut")
    if status == "a_reprendre":
        return ActionErpPiece(statut="a_reprendre")
    if status == "csv_exporte":
        return ActionErpPiece(statut="csv_exporte", destination="csv")
    destination, reference = action.get("destination"), action.get("reference")
    if status == "brouillon_cree" and destination in ("odoo", "erpnext"):
        ref = reference if isinstance(reference, str) else None
        url = draft_link(unit, destination, ref) if draft_link and ref else None
        return ActionErpPiece(
            statut="brouillon_cree", destination=destination, reference=ref, lien=url
        )
    return None


def _draft_retry_reason(data: Mapping[str, Any]) -> str:
    if data.get("motif") == "arret_gouvernance":
        return "L'envoi ERP ou l'export est suspendu pour cette unité."
    return "L'envoi du brouillon ou l'export a échoué. Une reprise technique est nécessaire."


def _governance_step(run: RunInspection) -> str | None:
    step = run.step or ""
    if step.startswith(GOVERNANCE_WAIT_PREFIX):
        return step.removeprefix(GOVERNANCE_WAIT_PREFIX)
    return None


def _step_status(
    step: str, run: RunInspection, history: Mapping[str, str], status: DocumentStatus
) -> StepStatus:
    governance_step = _governance_step(run)
    if step == (governance_step or _active_step(run, status)):
        return "en_attente" if governance_step else _ACTIVE_STATES.get(status, "en_attente")
    if step in history:
        return "bloquee" if step == EINVOICE_STEP and status == "arrete" else "terminee"
    if step == EXTRACTION_STEP and history.get(EINVOICE_STEP) in {"lue", "incoherente"}:
        return "non_requise"
    return "non_executee" if status in {"arrete", "termine", "rejete", "echec"} else "a_venir"


def _active_step(run: RunInspection, status: DocumentStatus) -> str | None:
    if run.step in {WAIT_STEP, LOT_REVIEW_STEP}:
        return EXTRACTION_STEP
    if run.step == CONTROLS_WAIT_STEP or (
        run.step == CONTROLS_REVIEW_STEP and status == "a_revoir"
    ):
        return CONTROLS_STEP
    return run.step


def _reason(  # noqa: PLR0911 (motifs selon l'étape)
    run: RunInspection,
    status: DocumentStatus,
    history: Mapping[str, str],
    refusal: str | None,
    data: Mapping[str, Any],
) -> str | None:
    if _governance_step(run):
        return "Cette étape est suspendue par la gouvernance pour cette unité."
    if status == "arrete":
        code = refusal or history.get(EINVOICE_STEP, "")
        return _REASONS.get(
            code, "Le traitement s'est arrêté. Aucun motif détaillé n'a été enregistré."
        )
    if status == "echec":
        return "Une erreur technique a interrompu le traitement."
    motif = run.data.get("motif_extraction")
    if status == "a_revoir":
        return _control_reason(data) if run.step == CONTROLS_REVIEW_STEP else _REASONS[LOT_AMBIGU]
    return (
        _REASONS.get(motif, "L'extraction automatique n'a pas abouti pour cette pièce.")
        if status == "attente_extraction" and isinstance(motif, str)
        else None
    )


def _control_reason(data: Mapping[str, Any]) -> str:
    codes = [check.get("motif") for check in data.get("controles", ())]
    codes.extend(data.get("revues", ()))
    return next(
        (
            _CONTROL_REASONS[code]
            for code in codes
            if isinstance(code, str) and code in _CONTROL_REASONS
        ),
        "Les contrôles de cette pièce nécessitent une revue.",
    )


def _status(run: RunInspection) -> DocumentStatus:
    if run.failed:
        return "echec"
    if run.waiting:
        return (
            "en_cours"
            if _governance_step(run)
            else _WAITING_STATUSES.get(run.step, "attente_extraction")
        )
    if run.step is not None:
        return "en_cours"
    return _DECISIONS.get(run.outcome or "", "arrete")
