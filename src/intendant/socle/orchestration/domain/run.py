"""Un traitement (« run ») : son état, et qui peut décider quand il attend un humain."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

_WORKFLOW = re.compile(r"[a-z][a-z0-9_]*")
_ORG_UNIT = re.compile(r"(?:[a-z0-9-]+(?:/[a-z0-9-]+)*)?")


class OrchestrationError(Exception):
    """Base des erreurs de l'orchestration."""


class InvalidRunRequestError(OrchestrationError, ValueError):
    """Demande de traitement mal formée : rien n'est lancé."""


class UnknownRunError(OrchestrationError):
    """Aucun traitement ne porte cet identifiant."""


class DecisionRefusedError(OrchestrationError):
    """La décision ne peut pas être prise : traitement non en attente ou UO non habilitée."""


class RunStatus(StrEnum):
    EN_ATTENTE = "en_attente"
    TERMINE = "termine"
    ECHEC = "echec"  # une étape a échoué : l'état est conservé pour l'analyse


class Decision(StrEnum):
    APPROUVE = "approuve"
    REJETE = "rejete"


@dataclass(frozen=True, slots=True)
class RunRequest:
    """`inputs` : valeurs techniques du traitement (références, montants), pas de texte libre."""

    workflow: str
    org_unit: str
    inputs: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not _WORKFLOW.fullmatch(self.workflow):
            raise InvalidRunRequestError(f"traitement invalide : {self.workflow!r}")
        if not _ORG_UNIT.fullmatch(self.org_unit):
            raise InvalidRunRequestError(f"UO invalide : {self.org_unit!r}")


@dataclass(frozen=True, slots=True)
class RunState:
    """`step` : étape en attente, s'il y en a une ; `outcome` : décision finale, une fois prise."""

    run_id: str
    workflow: str
    org_unit: str
    status: RunStatus
    step: str | None
    outcome: str | None
    versioned_review: bool = False
    retryable: bool = False


@dataclass(frozen=True, slots=True)
class RunData:
    run_id: str
    org_unit: str
    inputs: Mapping[str, str]
    data: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class RunInspection(RunData):
    step: str | None
    waiting: bool
    failed: bool
    outcome: str | None


def check_decision(run: RunState, decider_unit: str) -> None:
    """L'UO du traitement, ou l'un de ses ancêtres, décide d'un traitement en attente."""
    if run.status is not RunStatus.EN_ATTENTE:
        raise DecisionRefusedError(f"traitement {run.run_id} : pas en attente de décision")
    if run.versioned_review:
        raise DecisionRefusedError("Cette décision requiert la revue versionnée.")
    if run.retryable:
        raise DecisionRefusedError("Ce traitement requiert une reprise technique.")
    inside = (
        not decider_unit
        or run.org_unit == decider_unit
        or run.org_unit.startswith(f"{decider_unit}/")
    )
    if not inside:
        raise DecisionRefusedError(
            f"traitement {run.run_id} : l'UO {decider_unit} ne peut pas décider pour {run.org_unit}"
        )
