"""Raccorde les demandes de brouillon au traitement documentaire S19."""

from collections.abc import Callable, Mapping
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

from intendant.documents.application.draft_requests import (
    DraftGrant,
    DraftGrants,
    DraftPolicy,
    DraftRequest,
    DraftRequestConflictError,
    DraftRequestUnavailableError,
    DraftVersion,
    GrantState,
    RequestStatus,
)
from intendant.documents.application.drafts import APPROVED_DRAFT_STATUSES, DRAFT_RETRY, DRAFT_STEP
from intendant.documents.application.extraction import document_reference_matches
from intendant.documents.application.ingestion import DOCUMENT_WORKFLOW
from intendant.documents.application.validation import DocumentValidation, KindLookup
from intendant.documents.domain.document_type import Action
from intendant.socle.identite.public import Identity
from intendant.socle.orchestration.public import (
    DecisionRefusedError,
    RunInspection,
    WorkflowServices,
)


@dataclass(frozen=True, slots=True)
class _Target:
    run_id: str
    key: DraftVersion
    policy: DraftPolicy
    piece: Mapping[str, Any]
    can_review: bool
    retryable: bool

    def result(self, grant: DraftGrant) -> DraftRequest:
        action = self.piece.get(DRAFT_STEP, {}).get("statut")
        status: RequestStatus = grant.state
        if grant.state == "autorisee" and action in (
            "brouillon_cree",
            "csv_exporte",
            "a_reprendre",
        ):
            status = action
        elif grant.state == "autorisee" and self.policy.mode == "validation" and not grant.reviewed:
            status = "en_attente_validation"
        return DraftRequest(self.key.unit, self.key.version, status)


@dataclass(frozen=True, slots=True)
class DraftRequests:
    workflows: Callable[[], WorkflowServices]
    readable_units: Callable[[str], set[str]]
    validation: DocumentValidation
    policy: Callable[[str], DraftPolicy]
    grants: DraftGrants
    clients: frozenset[str]
    audit: Callable[[Identity, str, str, str], None]

    paused: Callable[[str, str], bool] | None = None

    def _target(self, flows: WorkflowServices, user: Identity, piece_id: str) -> _Target:
        units = self.readable_units(user.user_name) if user.roles else set()
        run_id, _, child = piece_id.partition("--")
        run = flows.inspect_run(DOCUMENT_WORKFLOW, run_id, units) if units else None
        if run is None or not document_reference_matches(run.org_unit, run.inputs):
            raise DraftRequestUnavailableError
        return self._target_from_run(run, user, child)

    def _target_from_run(
        self, run: RunInspection, user: Identity, child: str, kind_for: KindLookup | None = None
    ) -> _Target:
        piece = _part(run, child)
        if piece is None:
            raise DraftRequestUnavailableError
        lookup = kind_for or self.validation.kind_for
        kind = lookup(run.org_unit, piece)
        state = piece.get("validation", {})
        version = state.get("version")
        if (
            kind is None
            or kind.canonical != "facture"
            or kind.action is Action.NONE
            or state.get("statut") not in APPROVED_DRAFT_STATUSES
            or type(version) is not int
        ):
            raise DraftRequestUnavailableError
        policy = self.policy(run.org_unit)
        return _Target(
            run.run_id,
            DraftVersion(run.org_unit, child or run.inputs["empreinte"], version),
            policy,
            piece,
            self.validation.can_review(kind, piece, user.roles),
            (run.waiting and run.step == DRAFT_RETRY) or (run.failed and run.step == DRAFT_STEP),
        )

    def request(self, user: Identity, piece_id: str) -> DraftRequest:
        if user.client_id not in self.clients:
            raise DraftRequestUnavailableError
        flows = self.workflows()
        try:
            target = self._target(flows, user, piece_id)
            if self.paused is not None and self.paused(target.key.unit, "demander_brouillon"):
                raise DraftRequestUnavailableError
            if target.policy.mode is None or target.policy.role not in user.roles:
                raise DraftRequestUnavailableError
            grant = self.grants.get(target.key)
            if grant is None:
                if not target.retryable:
                    raise DraftRequestUnavailableError
                self.audit(user, "demander_brouillon", "demande", target.key.unit)
                grant = self.grants.create(
                    target.key,
                    DraftGrant(
                        "autorisee" if target.policy.mode == "direct" else "en_attente_validation",
                        user.client_id or "",
                    ),
                    user.actor,
                )
            if (
                grant.state == "autorisee"
                and target.retryable
                and (target.policy.mode == "direct" or grant.reviewed)
            ):
                return self._send(flows, user, piece_id, target, grant)
            return target.result(grant)
        finally:
            flows.close()

    def read(self, user: Identity, piece_id: str) -> DraftRequest:
        flows = self.workflows()
        try:
            target = self._target(flows, user, piece_id)
            grant = self.grants.get(target.key) if target.can_review else None
            if grant is None:
                raise DraftRequestUnavailableError
            return target.result(grant)
        finally:
            flows.close()

    def visible_status(
        self, run: RunInspection, user: Identity, piece_id: str, kind_for: KindLookup | None = None
    ) -> DraftRequest | None:
        child = piece_id.partition("--")[2]
        action = (_part(run, child) or {}).get(DRAFT_STEP, {})
        if (
            not user.roles
            or not document_reference_matches(run.org_unit, run.inputs)
            or (action.get("statut") != "attente_demande" and not action.get("mcp_managed"))
        ):
            return None
        try:
            target = self._target_from_run(run, user, child, kind_for)
        except DraftRequestUnavailableError:
            return None
        if not target.can_review:
            return None
        grant = self.grants.get(target.key)
        return target.result(grant) if grant else None

    def decide(self, user: Identity, piece_id: str, version: int, *, approve: bool) -> DraftRequest:
        flows = self.workflows()
        try:
            target = self._target(flows, user, piece_id)
            if not target.can_review:
                raise DraftRequestUnavailableError
            if self.paused is not None and self.paused(target.key.unit, "validation"):
                raise DraftRequestUnavailableError
            if target.key.version != version:
                raise DraftRequestConflictError
            grant = self.grants.get(target.key)
            if grant is None:
                raise DraftRequestUnavailableError
            if target.policy.mode != "validation" or grant.client not in self.clients:
                raise DraftRequestConflictError
            state: GrantState = "autorisee" if approve else "refusee"
            if target.result(grant).statut == "en_attente_validation":
                self.audit(user, "decider_brouillon", state, target.key.unit)
                if not self.grants.decide(target.key, state, user.actor):
                    raise DraftRequestConflictError
                grant = DraftGrant(state, grant.client, reviewed=True)
            elif grant.state != state:
                raise DraftRequestConflictError
            if approve and target.retryable:
                return self._send(flows, user, piece_id, target, grant)
            return target.result(grant)
        finally:
            flows.close()

    def _send(
        self,
        flows: WorkflowServices,
        user: Identity,
        piece_id: str,
        target: _Target,
        grant: DraftGrant,
    ) -> DraftRequest:
        # Une autre requête a pu terminer le traitement sous son verrou.
        with suppress(DecisionRefusedError):
            flows.retry(target.run_id)
        updated = self._target(flows, user, piece_id)
        if updated.key != target.key:
            raise DraftRequestConflictError
        return updated.result(grant)


def _part(run: RunInspection, child: str) -> Mapping[str, Any] | None:
    parts: list[Mapping[str, Any]] = run.data.get("pieces", [run.data])
    return next((part for part in parts if part.get("id", "") == child), None)
