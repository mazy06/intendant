"""Autorisations versionnées des brouillons sollicités par MCP."""

from dataclasses import dataclass
from typing import Literal, Protocol

DraftMode = Literal["direct", "validation"]
GrantState = Literal["en_attente_validation", "autorisee", "refusee"]
RequestStatus = Literal[
    "en_attente_validation", "autorisee", "refusee", "brouillon_cree", "csv_exporte", "a_reprendre"
]


@dataclass(frozen=True, slots=True)
class DraftPolicy:
    mode: DraftMode | None
    role: str


@dataclass(frozen=True, slots=True)
class DraftVersion:
    unit: str
    reference: str
    version: int


@dataclass(frozen=True, slots=True)
class DraftGrant:
    state: GrantState
    client: str
    reviewed: bool = False


class DraftGrants(Protocol):
    def get(self, key: DraftVersion) -> DraftGrant | None: ...
    def create(self, key: DraftVersion, grant: DraftGrant, actor: str) -> DraftGrant: ...
    def decide(self, key: DraftVersion, state: GrantState, actor: str) -> bool: ...


@dataclass(frozen=True, slots=True)
class DraftRequest:
    uo: str
    version: int
    statut: RequestStatus


class DraftRequestUnavailableError(Exception):
    """La facture ou l'autorisation nécessaire est indisponible."""


class DraftRequestConflictError(Exception):
    """La version ou la politique a changé."""
