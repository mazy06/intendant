"""Revue web des demandes de brouillon du produit Documents."""

from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from pydantic import BaseModel, ConfigDict, Field

from intendant.documents.application.draft_requests import (
    DraftRequest,
    DraftRequestConflictError,
    DraftRequestUnavailableError,
    RequestStatus,
)
from intendant.documents.entrypoints.draft_request_service import DraftRequests
from intendant.documents.entrypoints.http import PIECE_ID_PATTERN
from intendant.organisation.public import OrganisationError
from intendant.socle.audit.public import AuditLogError
from intendant.socle.identite.public import Identity
from intendant.socle.orchestration.public import OrchestrationError


class DraftRequestOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    uo: str
    version: int
    statut: RequestStatus


class DraftDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    decision: Literal["approuver", "refuser"]


def build_draft_requests_router(
    identity: Callable[..., Identity], requests: DraftRequests
) -> APIRouter:
    router = APIRouter(prefix="/v1/demandes-brouillon", tags=["documents"])

    @router.get("/{piece_id}", operation_id="lireDemandeBrouillon")
    def read(
        piece_id: Annotated[str, Path(pattern=PIECE_ID_PATTERN)],
        user: Annotated[Identity, Depends(identity)],
        response: Response,
    ) -> DraftRequest:
        response.headers["Cache-Control"] = "no-store"
        return _run(lambda: requests.read(user, piece_id))

    @router.post("/{piece_id}/decision", operation_id="deciderDemandeBrouillon")
    def decide(
        piece_id: Annotated[str, Path(pattern=PIECE_ID_PATTERN)],
        user: Annotated[Identity, Depends(identity)],
        decision: DraftDecision,
        response: Response,
    ) -> DraftRequest:
        response.headers["Cache-Control"] = "no-store"
        return _run(
            lambda: requests.decide(
                user, piece_id, decision.version, approve=decision.decision == "approuver"
            )
        )

    return router


def _run(operation: Callable[[], DraftRequest]) -> DraftRequest:
    try:
        return operation()
    except DraftRequestUnavailableError:
        raise HTTPException(404, "Demande indisponible.") from None
    except DraftRequestConflictError:
        raise HTTPException(409, "La demande, la version ou la politique a changé.") from None
    except (OSError, AuditLogError, OrganisationError, OrchestrationError):
        raise HTTPException(503, "Service de brouillons indisponible.") from None
