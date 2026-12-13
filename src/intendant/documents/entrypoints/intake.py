"""Paramétrage des sources de factures et déclenchement d'une relève."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from intendant.documents.application.errors import DocumentsError
from intendant.documents.application.ingestion import IngestionReport
from intendant.documents.application.intake import (
    INTAKE_SOURCE,
    LOCAL_IMPORT_MAX_BYTES,
    LOCAL_IMPORT_SOURCE,
    BrowsableIntake,
    IntakeChoice,
    IntakeFolders,
    IntakeKind,
    IntakePreferences,
    IntakeProfile,
)
from intendant.organisation.public import OrganisationError
from intendant.socle.identite.public import Identity
from intendant.socle.orchestration.public import OrchestrationError


class IntakeState(BaseModel):
    unites: list[str]
    uo: str | None
    modifiable: bool
    source: IntakeChoice | None
    profils: list[IntakeProfile]


class IntakeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: IntakeKind
    cible: str = Field(max_length=180)
    dossier: str | None = Field(default=None, max_length=180)


class IntakeReport(BaseModel):
    bilan: dict[str, int]


@dataclass(frozen=True, slots=True)
class _IntakeAccess:
    readable_units: Callable[[str], set[str]]
    preferences: IntakePreferences
    run_import: Callable[[str], IngestionReport]
    admin_role: str

    def state(self, user: Identity, unit: str | None) -> IntakeState:
        units = sorted(self.readable_units(user.user_name) - {""})
        if unit is not None and unit not in units:
            raise HTTPException(404, "Unité indisponible.")
        selected = unit or (units[0] if units else None)
        return IntakeState(
            unites=units,
            uo=selected,
            modifiable=self.admin_role in user.roles,
            source=self.preferences.read(selected) if selected else None,
            profils=self.preferences.profiles(selected) if selected else [],
        )

    def require_write(self, user: Identity, unit: str) -> None:
        if not unit or unit not in self.readable_units(user.user_name):
            raise HTTPException(404, "Unité indisponible.")
        if self.admin_role not in user.roles:
            raise HTTPException(
                403, "La modification des sources est réservée aux administrateurs."
            )

    def synchronize(self, user: Identity, unit: str) -> IntakeReport:
        self.require_write(user, unit)
        if self.preferences.read(unit) is None:
            raise HTTPException(409, "Enregistrez une source avant de lancer une relève.")
        report = self.run_import(unit)
        if {"gouvernance", "secteur"} & report.errors.keys():
            raise HTTPException(423, "La relève est suspendue pour cette unité.")
        if report.errors:
            raise HTTPException(503, "La source sélectionnée est injoignable.")
        return IntakeReport(bilan=report.counts(INTAKE_SOURCE))


Unit = Annotated[str, Query(max_length=256)]


def build_intake_router(  # noqa: PLR0913 (dépendances fournies par la composition, le rôle nommé)
    identity: Callable[..., Identity],
    readable_units: Callable[[str], set[str]],
    preferences: IntakePreferences,
    run_import: Callable[[str], IngestionReport],
    receive_local: Callable[[str, str, bytes], IngestionReport],
    *,
    admin_role: str,
) -> APIRouter:
    """`admin_role` : rôle qui modifie les sources, fourni par la composition (gouvernance)."""
    router = APIRouter(prefix="/v1/factures/sources", tags=["documents"])
    access = _IntakeAccess(readable_units, preferences, run_import, admin_role)

    @router.get("", operation_id="lireSourceFactures")
    def read(
        user: Annotated[Identity, Depends(identity)],
        response: Response,
        uo: Annotated[str | None, Query(max_length=256)] = None,
    ) -> IntakeState:
        response.headers["Cache-Control"] = "no-store"
        try:
            return access.state(user, uo)
        except (OrganisationError, OSError):
            raise HTTPException(503, "Configuration des sources indisponible.") from None

    @router.put("", operation_id="modifierSourceFactures")
    def choose(
        user: Annotated[Identity, Depends(identity)],
        uo: Unit,
        body: IntakeInput,
        response: Response,
    ) -> IntakeState:
        response.headers["Cache-Control"] = "no-store"
        try:
            access.require_write(user, uo)
            choice = IntakeChoice(body.type, body.cible.strip(), body.dossier or None)
            preferences.choose(uo, choice)
            return access.state(user, uo)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
        except (OrganisationError, OSError):
            raise HTTPException(503, "Configuration des sources indisponible.") from None

    @router.post("/releve", operation_id="synchroniserSourceFactures")
    def sync(
        user: Annotated[Identity, Depends(identity)], uo: Unit, response: Response
    ) -> IntakeReport:
        response.headers["Cache-Control"] = "no-store"
        try:
            return access.synchronize(user, uo)
        except (OrganisationError, OrchestrationError, DocumentsError, OSError):
            raise HTTPException(503, "La relève est momentanément indisponible.") from None

    router.include_router(_folders_router(identity, access))
    router.include_router(_local_import_router(identity, access, receive_local))
    return router


def _local_import_router(
    identity: Callable[..., Identity],
    access: _IntakeAccess,
    receive: Callable[[str, str, bytes], IngestionReport],
) -> APIRouter:
    router = APIRouter()

    @router.post(
        "/import-local",
        operation_id="importerPieceLocale",
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {
                    "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
                },
            }
        },
    )
    async def upload(
        user: Annotated[Identity, Depends(identity)],
        uo: Unit,
        nom: Annotated[str, Query(min_length=1, max_length=255)],
        request: Request,
        response: Response,
    ) -> IntakeReport:
        response.headers["Cache-Control"] = "no-store"
        try:
            await run_in_threadpool(access.require_write, user, uo)
            content = bytearray()
            async for chunk in request.stream():
                if len(content) + len(chunk) > LOCAL_IMPORT_MAX_BYTES:
                    raise HTTPException(413, "Une pièce ne peut pas dépasser 20 Mio.")
                content.extend(chunk)
            report = await run_in_threadpool(receive, uo, nom, bytes(content))
        except (OrganisationError, OrchestrationError, DocumentsError, OSError):
            raise HTTPException(503, "L'import est momentanément indisponible.") from None
        if {"gouvernance", "secteur"} & report.errors.keys():
            raise HTTPException(423, "La relève est suspendue pour cette unité.")
        return IntakeReport(bilan=report.counts(LOCAL_IMPORT_SOURCE))

    return router


class FolderQuery(BaseModel):
    uo: str = Field(max_length=256)
    type: BrowsableIntake
    connexion: str = Field(default="", max_length=63)
    chemin: str = Field(default="", max_length=180)


def _folders_router(identity: Callable[..., Identity], access: _IntakeAccess) -> APIRouter:
    router = APIRouter()

    @router.get("/dossiers", operation_id="listerDossiersSourceFactures")
    def folders(
        user: Annotated[Identity, Depends(identity)],
        query: Annotated[FolderQuery, Query()],
        response: Response,
    ) -> IntakeFolders:
        response.headers["Cache-Control"] = "no-store"
        try:
            access.require_write(user, query.uo)
            return access.preferences.browse(query.uo, query.type, query.connexion, query.chemin)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
        except (OrganisationError, OSError):
            raise HTTPException(503, "Impossible de consulter ce dossier.") from None

    return router
