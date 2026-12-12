"""Consultation des métadonnées des pièces admises dans les UO de l'utilisateur."""

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from pydantic import BaseModel, Field

from intendant.documents.application.controls import (
    CONTROLS_REVIEW_STEP,
    CONTROLS_STEP,
    VALIDATION_WAIT_STEP,
)
from intendant.documents.application.drafts import DRAFT_STEP
from intendant.documents.application.einvoice import CONTROLS_WAIT_STEP, EINVOICE_STEP
from intendant.documents.application.extraction import (
    EXTRACTION_STEP,
    LOT_REVIEW_STEP,
    document_reference_matches,
)
from intendant.documents.application.ingestion import RECORD_STEP, WAIT_STEP
from intendant.documents.application.validation import DECISION_STEP
from intendant.documents.domain.ingestion import Mime, detect_mime, fingerprint
from intendant.documents.domain.pdf_lot import LOT_AMBIGU
from intendant.organisation.public import OrganisationError
from intendant.socle.audit.public import AuditEvent, CorruptRecord
from intendant.socle.identite.public import Identity
from intendant.socle.orchestration.public import OrchestrationError, RunInspection

PAGE_SIZE = 30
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
    memoire_fournisseur: bool = False


class PiecesRecues(BaseModel):
    pieces: list[PieceRecue]
    page_suivante: bool


def build_documents_router(  # noqa: PLR0913 (dépendances des deux routes injectées)
    identity: Callable[..., Identity],
    readable_units: Callable[[str], set[str]],
    inspect_runs: Callable[[set[str], int, int], list[RunInspection]],
    audit_records: Callable[[], Iterable[AuditEvent | CorruptRecord]],
    *,
    inspect_run: Callable[[str, set[str]], RunInspection | None],
    read_file: Callable[[str], bytes],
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
        page: Annotated[int, Query(ge=1)] = 1,
    ) -> PiecesRecues:
        response.headers["Cache-Control"] = "no-store"
        try:
            units = readable_units(user.user_name)
            runs = inspect_runs(units, (page - 1) * PAGE_SIZE, PAGE_SIZE + 1) if units else []
            batch = runs[:PAGE_SIZE]
            steps, refusals = _history(batch, audit_records()) if batch else ({}, {})
        except (OSError, OrganisationError, OrchestrationError):
            raise HTTPException(503, "consultation des pièces indisponible") from None
        return PiecesRecues(
            pieces=[
                piece
                for run in batch
                for piece in _pieces(run, steps.get(run.run_id, {}), refusals.get(_source_key(run)))
            ],
            page_suivante=len(runs) > PAGE_SIZE,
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
        piece_id: Annotated[str, Path(pattern=r"^document_recu-[0-9a-f]{32}(--[0-9a-f]{32})?$")],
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

    return router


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


def _lot_pieces(run: RunInspection) -> list[dict[str, Any]]:
    pieces = run.data.get("pieces")
    return pieces if isinstance(pieces, list) else []


def _pieces(
    run: RunInspection, history: Mapping[str, str], refusal: str | None
) -> list[PieceRecue]:
    if parts := _lot_pieces(run):
        return [_piece(run, history, refusal, part=part) for part in parts]
    return [_piece(run, history, refusal)]


def _piece(
    run: RunInspection,
    history: Mapping[str, str],
    refusal: str | None,
    *,
    part: Mapping[str, Any] | None = None,
) -> PieceRecue:
    data = part if part is not None else run.data
    fields = data.get("champs", {})
    reference = fields.get("numero") if isinstance(fields, dict) else None
    kind = data.get("type")
    validation = data.get("validation", {}).get("statut")
    status = _PIECE_DECISIONS.get(validation, _status(run))
    if (
        status == "a_revoir"
        and run.step == CONTROLS_REVIEW_STEP
        and data.get("bilan_controles") == "conforme"
    ):
        status = "attente_validation"
    steps = [
        EtapePiece(code=step, libelle=label, statut=_step_status(step, run, history, status))
        for step, label in _STEP_LABELS.items()
    ]
    if validation is not None:
        steps.append(
            EtapePiece(
                code=DECISION_STEP,
                libelle="Validation",
                statut="en_attente" if validation == "en_attente" else "terminee",
            )
        )
    action = data.get(DRAFT_STEP, {})
    if action.get("statut") != "non_requise" and action:
        steps.append(
            EtapePiece(
                code=DRAFT_STEP,
                libelle={
                    "brouillon_cree": "Brouillon ERP",
                    "csv_exporte": "Export CSV",
                }.get(action["statut"], "Envoi du brouillon ou export"),
                statut="bloquee" if action["statut"] == "a_reprendre" else "terminee",
            )
        )
    return PieceRecue(
        id=f"{run.run_id}--{part['id']}" if part else run.run_id,
        uo=run.org_unit,
        source=run.inputs["source"],
        reference=reference
        if isinstance(reference, str) and reference
        else run.inputs["empreinte"][:12],
        type_mime=run.inputs["type_mime"],
        type_document=kind if isinstance(kind, str) else None,
        statut=status,
        etapes=steps,
        motif=(
            "L'envoi du brouillon ou l'export a échoué. Une reprise technique est nécessaire."
            if action.get("statut") == "a_reprendre"
            else _reason(run, status, history, refusal, data)
        ),
        plage_pdf=PlagePdf(debut=part["debut"], fin=part["fin"]) if part else None,
        controles=[
            ControlePiece(
                code=row["code"], statut=row["statut"], motif=_CONTROL_REASONS.get(row.get("motif"))
            )
            for row in data.get("controles", ())
        ],
        validation=validation,
        memoire_fournisseur=bool(data.get("references_memoire_fournisseur")),
    )


def _step_status(
    step: str, run: RunInspection, history: Mapping[str, str], status: DocumentStatus
) -> StepStatus:
    active_step = _active_step(run, status)
    if step == active_step:
        return _ACTIVE_STATES.get(status, "en_attente")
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


def _reason(
    run: RunInspection,
    status: DocumentStatus,
    history: Mapping[str, str],
    refusal: str | None,
    data: Mapping[str, Any],
) -> str | None:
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
        return _WAITING_STATUSES.get(run.step, "attente_extraction")
    if run.step is not None:
        return "en_cours"
    return _DECISIONS.get(run.outcome or "", "arrete")
