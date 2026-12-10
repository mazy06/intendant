"""Route `GET /v1/configuration-effective` : configuration effective d'une UO.

Les références de secrets (`env://`, `vault://`) sont masquées : ni la valeur ni
l'emplacement d'un secret ne sortent de l'API.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, JsonValue, TypeAdapter

from morphic.organisation.application.configuration import ResolveEffectiveConfiguration
from morphic.organisation.application.errors import OrganisationError, UnknownOrgUnitError
from morphic.organisation.domain.org_unit import InvalidOrgUnitPathError, OrgUnitPath
from morphic.organisation.domain.secrets import find_secret_references

MASK = "***"
# Les valeurs du pack viennent de YAML validé par le schéma : du JSON, revérifié ici.
_JSON = TypeAdapter(JsonValue)


class Parametre(BaseModel):
    chemin: str
    valeur: JsonValue
    origine: str
    secret: bool


class ConfigurationEffective(BaseModel):
    uo: str
    parametres: list[Parametre]
    surcharges_interdites: int


def build_configuration_router(resolve: ResolveEffectiveConfiguration) -> APIRouter:
    router = APIRouter(prefix="/v1", tags=["configuration"])

    @router.get(
        "/configuration-effective",
        summary="Configuration effective d'une UO et origine de chaque valeur",
        responses={
            400: {"description": "Chemin d'UO mal formé"},
            404: {"description": "UO inconnue"},
            503: {"description": "Pack illisible"},
        },
    )
    def configuration(
        uo: str = Query("", description="Chemin de l'UO ; vide pour le groupe", max_length=512),
    ) -> ConfigurationEffective:
        try:
            resolution = resolve.execute(OrgUnitPath(uo))
        except InvalidOrgUnitPathError as error:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
        except UnknownOrgUnitError:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"UO inconnue : {uo}") from None
        except OrganisationError:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "pack illisible") from None
        values = resolution.configuration.values
        secrets = find_secret_references(values)
        return ConfigurationEffective(
            uo=uo,
            parametres=[
                Parametre(
                    chemin=path,
                    valeur=MASK if path in secrets else _JSON.validate_python(values[path]),
                    origine=resolution.configuration.origin(path),
                    secret=path in secrets,
                )
                for path in sorted(values)
            ],
            surcharges_interdites=len(resolution.violations),
        )

    return router
