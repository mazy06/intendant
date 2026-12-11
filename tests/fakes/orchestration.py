"""Faux adaptateurs de l'orchestration : un exécuteur en mémoire, sans LangGraph."""

from __future__ import annotations

import itertools
from dataclasses import replace

from intendant.socle.orchestration.domain.run import (
    Decision,
    DecisionRefusedError,
    InvalidRunRequestError,
    RunRequest,
    RunState,
    RunStatus,
    UnknownRunError,
)


class ScriptedRunner:
    """Chaque traitement s'arrête en attente sur `validation_humaine`, sauf `pause=False`."""

    def __init__(self, *, pause: bool = True) -> None:
        self.runs: dict[str, RunState] = {}
        self.resumed: list[tuple[str, Decision]] = []
        self._pause = pause

    def start(self, run_id: str, request: RunRequest) -> RunState:
        if request.workflow != "approbation_depense":
            raise InvalidRunRequestError(f"traitement inconnu : {request.workflow}")
        if self._pause:
            state = RunState(
                run_id,
                request.workflow,
                request.org_unit,
                RunStatus.EN_ATTENTE,
                "validation_humaine",
                None,
            )
        else:
            state = RunState(
                run_id,
                request.workflow,
                request.org_unit,
                RunStatus.TERMINE,
                None,
                "approuve_auto",
            )
        self.runs[run_id] = state
        return state

    def resume(self, run_id: str, decision: Decision) -> RunState:
        current = self.state(run_id)
        if current.status is not RunStatus.EN_ATTENTE:
            raise DecisionRefusedError("pas en attente")
        self.resumed.append((run_id, decision))
        self.runs[run_id] = replace(
            current, status=RunStatus.TERMINE, step=None, outcome=decision.value
        )
        return self.runs[run_id]

    def state(self, run_id: str) -> RunState:
        try:
            return self.runs[run_id]
        except KeyError:
            raise UnknownRunError(run_id) from None


class SequentialIds:
    def __init__(self) -> None:
        self._counter = itertools.count(1)

    def new(self, workflow: str) -> str:
        return f"{workflow}-{next(self._counter)}"
