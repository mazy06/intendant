"""Choix du secteur et aperçu des modules dans le périmètre courant."""

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from intendant.organisation.application.errors import OrganisationError
from intendant.organisation.application.sectors import (
    RegisterConflictError,
    RegisterEntry,
    RegisterMove,
    RegisterUnavailableError,
    SectorRegisters,
    SectorSettings,
)
from intendant.organisation.domain.sectors import (
    REGISTERS,
    SECTOR_MODULES,
    TRANSVERSE_MODULES,
    Module,
    SectorRegister,
    UnitSector,
    effective_sector,
)
from intendant.socle.identite.public import Identity


class SectorWorkspace(BaseModel):
    unites: list[UnitSector]
    modifiable: bool
    profils: dict[str, tuple[Module, ...]]
    catalogue: dict[Module, SectorRegister]
    transverses: tuple[Module, ...]


class SectorChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    secteur: str | None = Field(max_length=60)


def build_sectors_router(
    identity: Callable[..., Identity],
    manageable_units: Callable[[str], set[str]],
    settings: SectorSettings,
    admin_role: str,
    *,
    registers: SectorRegisters,
) -> APIRouter:
    router = APIRouter(prefix="/v1/secteurs-organisationnels", tags=["configuration"])

    def workspace(user: Identity, units: set[str]) -> SectorWorkspace:
        assignments = settings.read()
        return SectorWorkspace(
            unites=[effective_sector(unit, assignments) for unit in sorted(units)],
            modifiable=admin_role in user.roles,
            profils=SECTOR_MODULES,
            catalogue=REGISTERS,
            transverses=TRANSVERSE_MODULES,
        )

    @router.get("", operation_id="lireSecteursOrganisationnels")
    def read(user: Annotated[Identity, Depends(identity)], response: Response) -> SectorWorkspace:
        response.headers["Cache-Control"] = "no-store"
        try:
            return workspace(user, manageable_units(user.user_name))
        except (OrganisationError, OSError):
            raise HTTPException(503, "Secteurs indisponibles.") from None

    @router.put("", operation_id="modifierSecteurOrganisationnel")
    def choose(
        user: Annotated[Identity, Depends(identity)],
        uo: Annotated[str, Query(max_length=512)],
        choice: SectorChoice,
        response: Response,
    ) -> SectorWorkspace:
        response.headers["Cache-Control"] = "no-store"
        try:
            units = manageable_units(user.user_name)
            if uo not in units:
                raise HTTPException(404, "Unité indisponible.")
            if admin_role not in user.roles:
                raise HTTPException(
                    403, "La modification du secteur est réservée aux administrateurs."
                )
            if choice.secteur is not None and choice.secteur not in SECTOR_MODULES:
                raise HTTPException(422, "Secteur inconnu.")
            settings.choose(uo, choice.secteur)
            return workspace(user, units)
        except (OrganisationError, OSError):
            raise HTTPException(503, "Secteurs indisponibles.") from None

    router.include_router(_register_routes(identity, manageable_units, registers, admin_role))
    return router


Unit = Annotated[str, Query(max_length=512)]


class RegisterPage(BaseModel):
    dossiers: list[RegisterEntry]
    page_suivante: bool


class RegisterInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reference: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=70)]
    intitule: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class RegisterStageInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    etape: str = Field(max_length=60)
    version: int = Field(ge=1)


_PAGE_SIZE = 25


def _register_routes(  # noqa: C901 (assemblage des routes du registre)
    identity: Callable[..., Identity],
    manageable_units: Callable[[str], set[str]],
    registers: SectorRegisters,
    admin_role: str,
) -> APIRouter:
    router = APIRouter(prefix="/modules/{module}")

    def authorize(
        user: Identity, unit: str, module: Module, *, write: bool = False
    ) -> SectorRegister:
        register = REGISTERS.get(module)
        if register is None or unit not in manageable_units(user.user_name):
            raise HTTPException(404, "Registre ou unité indisponible.")
        if write and admin_role not in user.roles:
            raise HTTPException(
                403, "La modification du registre est réservée aux administrateurs."
            )
        return register

    @router.get("", operation_id="listerDossiersSectoriels")
    def list_cases(
        user: Annotated[Identity, Depends(identity)],
        module: Module,
        uo: Unit,
        response: Response,
        page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    ) -> RegisterPage:
        response.headers["Cache-Control"] = "no-store"
        try:
            authorize(user, uo, module)
            entries = registers.list(uo, module, (page - 1) * _PAGE_SIZE, _PAGE_SIZE + 1)
            return RegisterPage(
                dossiers=entries[:_PAGE_SIZE], page_suivante=len(entries) > _PAGE_SIZE
            )
        except (RegisterUnavailableError, OrganisationError, OSError) as exc:
            raise _register_error(exc) from None

    @router.post("", operation_id="creerDossierSectoriel", status_code=201)
    def add_case(
        user: Annotated[Identity, Depends(identity)], module: Module, uo: Unit, body: RegisterInput
    ) -> RegisterEntry:
        try:
            register = authorize(user, uo, module, write=True)
            return registers.add(uo, module, body.reference, body.intitule, register.etapes[0].id)
        except (RegisterUnavailableError, RegisterConflictError, OrganisationError, OSError) as exc:
            raise _register_error(exc) from None

    @router.put("/{dossier}", operation_id="modifierEtapeDossierSectoriel")
    def move_case(
        user: Annotated[Identity, Depends(identity)],
        module: Module,
        uo: Unit,
        dossier: Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")],
        body: RegisterStageInput,
    ) -> RegisterEntry:
        try:
            register = authorize(user, uo, module, write=True)
            if not any(stage.id == body.etape for stage in register.etapes):
                raise HTTPException(422, "Étape inconnue pour ce registre.")
            return registers.move(uo, module, RegisterMove(dossier, body.etape, body.version))
        except (RegisterUnavailableError, RegisterConflictError, OrganisationError, OSError) as exc:
            raise _register_error(exc) from None

    return router


def _register_error(error: Exception) -> HTTPException:
    if isinstance(error, RegisterUnavailableError):
        return HTTPException(404, "Registre ou dossier indisponible pour cette unité.")
    if isinstance(error, RegisterConflictError):
        return HTTPException(409, str(error))
    return HTTPException(503, "Registre momentanément indisponible.")
