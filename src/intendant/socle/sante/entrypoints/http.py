"""Routes `/health/live` (vivacité) et `/health` (prête : dépendances joignables)."""

from __future__ import annotations

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from intendant.socle.sante.public import CheckReadiness


class Vivacite(BaseModel):
    statut: str


class Dependance(BaseModel):
    nom: str
    statut: str


class Sante(BaseModel):
    statut: str
    dependances: list[Dependance]


def build_health_router(readiness: CheckReadiness) -> APIRouter:
    router = APIRouter(prefix="/health", tags=["santé"])

    @router.get("/live", summary="Le processus répond", operation_id="vivacite")
    def live() -> Vivacite:
        return Vivacite(statut="ok")

    @router.get(
        "",
        summary="Prête : chaque dépendance répond",
        operation_id="etatDesDependances",
        responses={503: {"model": Sante, "description": "Au moins une dépendance indisponible"}},
    )
    def ready(response: Response) -> Sante:
        report = readiness.execute()
        if not report.ready:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return Sante(
            statut=report.status.value,
            dependances=[
                Dependance(nom=d.name, statut=d.status.value) for d in report.dependencies
            ],
        )

    return router
