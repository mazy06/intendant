"""Routes de consultation de la configuration, pour l'utilisateur authentifié.

- `GET /v1/unites-organisationnelles` : UO que l'utilisateur peut consulter ;
- `GET /v1/configuration-effective?uo=…` : configuration effective d'une de ces UO.

Les références de secrets (`env://`, `vault://`) sont masquées : ni la valeur ni
l'emplacement d'un secret ne sortent de l'API. Une UO hors du périmètre de l'utilisateur,
existante ou non, répond 403 et le refus est audité.
"""

# Sans `from __future__ import annotations` : FastAPI lit les annotations des routes à leur
# création, dont la dépendance `identity`, locale à `build_configuration_router`.
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, JsonValue, TypeAdapter

from intendant.organisation.application.configuration import ReadEffectiveConfiguration
from intendant.organisation.application.errors import (
    AccessDeniedError,
    AuditUnavailableError,
    OrganisationError,
)
from intendant.organisation.domain.configuration import Resolution
from intendant.organisation.domain.org_unit import InvalidOrgUnitPathError, OrgUnitPath
from intendant.organisation.domain.secrets import find_secret_references
from intendant.socle.identite.public import Identity

MASK = "***"
# Les valeurs du pack viennent de YAML validé par le schéma : du JSON, revérifié ici.
_JSON = TypeAdapter(JsonValue)
ReaderFor = Callable[[str], ReadEffectiveConfiguration]
_AUTH_ERRORS: dict[int | str, dict[str, str]] = {
    401: {"description": "Jeton absent ou invalide"},
    503: {"description": "Authentification, annuaire ou pack indisponible"},
}


class Parametre(BaseModel):
    chemin: str
    valeur: JsonValue
    origine: str
    origine_surcharge: str | None
    secret: bool
    verrouille: bool
    verrouille_par: str | None


class ConfigurationEffective(BaseModel):
    uo: str
    parametres: list[Parametre]
    surcharges_interdites: int


class UnitesOrganisationnelles(BaseModel):
    unites: list[str]


def build_configuration_router(
    reader_for: ReaderFor, identity: Callable[..., Identity]
) -> APIRouter:
    """`reader_for(acteur)` : le cas d'usage, audité au nom de l'utilisateur."""
    router = APIRouter(prefix="/v1", tags=["configuration"], responses=_AUTH_ERRORS)

    @router.get(
        "/unites-organisationnelles",
        summary="UO que l'utilisateur connecté peut consulter",
        operation_id="listerUnitesConsultables",
    )
    def unites(user: Annotated[Identity, Depends(identity)]) -> UnitesOrganisationnelles:
        try:
            units = reader_for(user.actor).readable_units(user.user_name)
        except OrganisationError:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "annuaire illisible") from None
        return UnitesOrganisationnelles(unites=[u.value for u in units])

    @router.get(
        "/configuration-effective",
        summary="Configuration effective d'une UO, origine et verrou de chaque valeur",
        operation_id="lireConfigurationEffective",
        responses={
            400: {"description": "Chemin d'UO mal formé"},
            403: {"description": "UO hors du périmètre de l'utilisateur"},
        },
    )
    def configuration(
        user: Annotated[Identity, Depends(identity)],
        uo: Annotated[
            str, Query(description="Chemin de l'UO ; vide pour le groupe", max_length=512)
        ] = "",
    ) -> ConfigurationEffective:
        try:
            resolution = reader_for(user.actor).execute(user.user_name, OrgUnitPath(uo))
        except InvalidOrgUnitPathError as error:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
        except AccessDeniedError as error:
            raise HTTPException(status.HTTP_403_FORBIDDEN, str(error)) from None
        except AuditUnavailableError:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE, "journal d'audit indisponible"
            ) from None
        except OrganisationError:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "pack illisible") from None
        return _describe(uo, resolution)

    return router


def _describe(uo: str, resolution: Resolution) -> ConfigurationEffective:
    configuration = resolution.configuration
    values = configuration.values
    secrets = find_secret_references(values)
    return ConfigurationEffective(
        uo=uo,
        parametres=[
            Parametre(
                chemin=path,
                valeur=MASK if path in secrets else _JSON.validate_python(values[path]),
                origine=configuration.origin(path),
                origine_surcharge=resolution.applied_overrides.get(path),
                secret=path in secrets,
                verrouille=configuration.locked_by(path) is not None,
                verrouille_par=configuration.locked_by(path),
            )
            for path in sorted(values)
        ],
        surcharges_interdites=len(resolution.violations),
    )
