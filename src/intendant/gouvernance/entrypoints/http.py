"""Console de gouvernance dans le périmètre de l'annuaire."""

from collections import deque
from collections.abc import Callable, Iterable, Iterator
from datetime import UTC, datetime
from tempfile import SpooledTemporaryFile
from typing import Annotated, Protocol

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, StrictBool

from intendant.gouvernance.domain.switches import TOOLS, Tool, ancestors
from intendant.organisation.public import OrganisationError
from intendant.socle.audit.public import AuditEvent, AuditLogError, CorruptRecord, verify_chain
from intendant.socle.identite.public import Identity
from intendant.socle.llm.public import LlmError, MonthlySpending

ROLE = "administrateur_gouvernance"
NO_CACHE = {"Cache-Control": "no-store"}
MAX_PAGE = 500
EVENTS = "application/octet-stream"


class UnitCost(BaseModel):
    uo: str
    parent: str | None
    cout_eur: str


class GovernanceUnits(BaseModel):
    mois: str
    unites: list[UnitCost]


class JournalEvent(BaseModel):
    horodatage: datetime
    acteur: str
    uo: str
    produit: str
    action: str
    resultat: str
    ressource: str


class GovernanceJournal(BaseModel):
    chaine_verifiee: bool
    evenements: list[JournalEvent]
    suite: bool


class SwitchChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    uo: Annotated[str, Query(max_length=512)]
    outil: Tool
    suspendu: StrictBool


class ToolStatus(BaseModel):
    outil: Tool
    suspendu: bool
    effectif: bool
    origine: str | None


class GovernanceSwitches(BaseModel):
    modifiable: bool
    outils: list[ToolStatus]


class SwitchStore(Protocol):
    def snapshot(self, unit: str) -> set[tuple[str, str]]: ...

    def change(self, unit: str, tool: Tool, *, paused: bool, audit: Callable[[], None]) -> None: ...


class SwitchAudit(Protocol):
    def __call__(self, user: Identity, change: SwitchChange) -> None: ...


def _verified(
    records: Callable[[], Iterable[AuditEvent | CorruptRecord]],
    units: set[str],
    collect: Callable[[JournalEvent], object],
) -> None:
    def scan() -> Iterator[AuditEvent | CorruptRecord]:
        for event in records():
            if isinstance(event, AuditEvent) and event.org_unit in units:
                collect(
                    JournalEvent(
                        horodatage=event.timestamp,
                        acteur=event.actor,
                        uo=event.org_unit,
                        produit=event.product,
                        action=event.action,
                        resultat=event.outcome,
                        ressource=event.resource,
                    )
                )
            yield event

    try:
        intact = verify_chain(scan()).intact
    except (OSError, AuditLogError):
        raise HTTPException(503, "Journal indisponible") from None
    if not intact:
        raise HTTPException(409, "La chaîne du journal ne peut pas être vérifiée")


def _download(stream: SpooledTemporaryFile[bytes]) -> Iterator[bytes]:
    with stream:
        while chunk := stream.read(65536):
            yield chunk


def build_governance_router(  # noqa: C901, PLR0913, PLR0915 (composition des routes)
    identity: Callable[..., Identity],
    readable_units: Callable[[str], set[str]],
    spending: MonthlySpending,
    records: Callable[[], Iterable[AuditEvent | CorruptRecord]],
    *,
    switches: SwitchStore,
    audit: SwitchAudit,
) -> APIRouter:
    router = APIRouter(prefix="/v1/gouvernance", tags=["gouvernance"])

    def scope(user: Identity, uo: str | None = None) -> set[str]:
        try:
            units = readable_units(user.user_name)
        except OrganisationError:
            raise HTTPException(503, "Annuaire indisponible") from None
        if uo is None:
            return units
        if uo not in units:
            raise HTTPException(404, "Unité introuvable")
        return {uo}

    @router.get("/unites", operation_id="listerUnitesGouvernance")
    def units(
        response: Response,
        user: Annotated[Identity, Depends(identity)],
        mois: Annotated[str | None, Query(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")] = None,
    ) -> GovernanceUnits:
        allowed = scope(user)
        month = mois or datetime.now(UTC).strftime("%Y-%m")
        try:
            costs = spending.execute(month) if allowed else {}
        except (OSError, LlmError):
            raise HTTPException(503, "Coûts indisponibles") from None
        response.headers.update(NO_CACHE)
        return GovernanceUnits(
            mois=month,
            unites=[
                UnitCost(
                    uo=unit,
                    cout_eur=str(costs.get(unit, 0)),
                    parent=next((x for x in reversed(ancestors(unit)[:-1]) if x in allowed), None),
                )
                for unit in sorted(allowed, key=lambda path: path.split("/") if path else [])
            ],
        )

    @router.get("/audit", operation_id="lireJournalGouvernance")
    def journal(
        response: Response,
        user: Annotated[Identity, Depends(identity)],
        uo: Annotated[str | None, Query(max_length=512)] = None,
        page: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 1,
    ) -> GovernanceJournal:
        limit = 50
        events: deque[JournalEvent] = deque(maxlen=page * limit + 1)
        _verified(records, scope(user, uo), events.append)
        response.headers.update(NO_CACHE)
        start = (page - 1) * limit
        return GovernanceJournal(
            chaine_verifiee=True,
            evenements=list(reversed(events))[start : start + limit],
            suite=len(events) > page * limit and page < MAX_PAGE,
        )

    @router.get(
        "/audit/export",
        operation_id="exporterJournalGouvernance",
        response_class=StreamingResponse,
        responses={200: {"content": {EVENTS: {"schema": {"type": "string", "format": "binary"}}}}},
    )
    def export(
        user: Annotated[Identity, Depends(identity)],
        uo: Annotated[str | None, Query(max_length=512)] = None,
    ) -> StreamingResponse:
        allowed = scope(user, uo)
        stream: SpooledTemporaryFile[bytes] = SpooledTemporaryFile(  # noqa: SIM115 (fermé après le flux)
            max_size=1024 * 1024, mode="w+b"
        )
        try:
            _verified(
                records,
                allowed,
                lambda event: stream.write(event.model_dump_json().encode("utf-8") + b"\n"),
            )
            stream.seek(0)
        except BaseException:
            stream.close()
            raise
        return StreamingResponse(
            _download(stream),
            media_type=EVENTS,
            headers={
                **NO_CACHE,
                "Content-Disposition": 'attachment; filename="journal-intendant.jsonl"',
            },
        )

    @router.get("/arret", operation_id="lireArretsGouvernance")
    def status(
        response: Response,
        user: Annotated[Identity, Depends(identity)],
        uo: Annotated[str, Query(max_length=512)],
    ) -> GovernanceSwitches:
        scope(user, uo)
        try:
            active = switches.snapshot(uo)
        except OSError:
            raise HTTPException(503, "État des traitements indisponible") from None
        response.headers.update(NO_CACHE)
        tools = []
        for tool in TOOLS:
            origin = next(
                (
                    unit
                    for unit in ancestors(uo)
                    if (unit, "produit") in active or (unit, tool) in active
                ),
                None,
            )
            tools.append(
                ToolStatus(
                    outil=tool,
                    suspendu=(uo, tool) in active,
                    effectif=origin is not None,
                    origine=origin,
                )
            )
        return GovernanceSwitches(modifiable=ROLE in user.roles, outils=tools)

    @router.put(
        "/arret",
        operation_id="modifierArretGouvernance",
        responses={
            403: {"description": "Administration de la gouvernance requise"},
        },
    )
    def change(
        payload: SwitchChange,
        user: Annotated[Identity, Depends(identity)],
    ) -> SwitchChange:
        if ROLE not in user.roles:
            raise HTTPException(403, "Administration de la gouvernance requise")
        scope(user, payload.uo)
        try:
            switches.change(
                payload.uo,
                payload.outil,
                paused=payload.suspendu,
                audit=lambda: audit(user, payload),
            )
        except (OSError, AuditLogError):
            raise HTTPException(503, "Modification indisponible") from None
        return payload

    return router
