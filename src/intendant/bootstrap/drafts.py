"""Composition des destinations de brouillons par configuration effective de l'UO."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from intendant.bootstrap.draft_grants import DraftGate, PackDraftPolicy, draft_clients, draft_store
from intendant.bootstrap.ingestion import documents_audit
from intendant.bootstrap.services import _document_catalog, build_pack_services
from intendant.documents.application.drafts import (
    DRAFT_RETRY,
    DRAFT_STEP,
    CreateDrafts,
    needs_draft_retry,
)
from intendant.documents.application.ports import DraftDestination
from intendant.documents.domain.draft import DraftError
from intendant.documents.infrastructure.draft_csv import DraftCsv
from intendant.documents.infrastructure.draft_erp import DraftHttp, ErpNextDrafts, OdooDrafts
from intendant.gouvernance.infrastructure.switches import Switches
from intendant.organisation.public import (
    OrganisationError,
    OrgUnitPath,
    ResolveRuntimeConfiguration,
    SecretValue,
)
from intendant.socle.observabilite.tracing import OtelTracer
from intendant.socle.orchestration.infrastructure.waiting_graph import ProductStep, StepResult

_MAX_ODOO_ID_LENGTH = 10
_SCOPE = "connectors.erp"


@dataclass(frozen=True, slots=True)
class DraftRouting:
    runtime: ResolveRuntimeConfiguration
    env: Mapping[str, str]
    csv: DraftCsv

    def __call__(self, unit: str) -> tuple[str, DraftDestination]:
        try:
            config = self.runtime.execute(OrgUnitPath(unit), _SCOPE)
        except OrganisationError:
            raise DraftError("configuration_erp_indisponible") from None
        kind = config.configuration.values.get(f"{_SCOPE}.type")
        if kind is None:
            return "csv", self.csv
        try:
            endpoint = config.value(f"{_SCOPE}.endpoint")
        except KeyError:
            raise DraftError("endpoint_erp_invalide") from None
        url = endpoint.reveal() if isinstance(endpoint, SecretValue) else endpoint
        if not isinstance(url, str):
            raise DraftError("endpoint_erp_invalide")
        if kind == "odoo":
            key, db, expense = self._values("ODOO", "API_KEY", "DATABASE", "EXPENSE_ACCOUNT")
            tax = self.env.get("INTENDANT_ODOO_DRAFT_TAX_ID", "").strip()
            return kind, OdooDrafts(
                DraftHttp(url, {"Authorization": f"Bearer {key}", "X-Odoo-Database": db}),
                _odoo_id(expense),
                _odoo_id(tax) if tax else None,
            )
        if kind == "erpnext":
            key, secret, company, expense, tax = self._values(
                "ERPNEXT",
                "API_KEY",
                "API_SECRET",
                "COMPANY",
                "EXPENSE_ACCOUNT",
                "TAX_ACCOUNT",
            )
            return kind, ErpNextDrafts(
                DraftHttp(url, {"Authorization": f"token {key}:{secret}"}),
                company,
                expense,
                tax,
            )
        raise DraftError("connecteur_erp_non_gere")

    def _values(self, kind: str, *names: str) -> list[str]:
        values = [self.env.get(f"INTENDANT_{kind}_DRAFT_{name}", "").strip() for name in names]
        if not all(values):
            raise DraftError("configuration_erp_incomplete")
        return values


def build_draft_actions(pack: Path, env: Mapping[str, str]) -> CreateDrafts:
    organization = build_pack_services(pack, env)
    csv = DraftCsv(pack / ".intendant" / "exports-documents")
    switches = Switches(pack)
    return CreateDrafts(
        _document_catalog(organization.resolve),
        DraftRouting(organization.runtime, env, csv),
        csv,
        documents_audit(pack, env),
        DraftGate(PackDraftPolicy(organization.resolve), draft_store(pack), draft_clients(env)),
        paused=lambda unit: switches.paused(unit, "brouillon_erp"),
    )


def _odoo_id(value: str) -> int:
    if not value.isascii() or not value.isdecimal() or len(value) > _MAX_ODOO_ID_LENGTH:
        raise DraftError("parametre_odoo_invalide")
    identifier = int(value)
    if not identifier:
        raise DraftError("parametre_odoo_invalide")
    return identifier


def draft_step(pack: Path, env: Mapping[str, str], tracer: OtelTracer) -> ProductStep:
    drafts = build_draft_actions(pack, env)

    def send(org_unit: str, inputs: Mapping[str, str], previous: Mapping[str, Any]) -> StepResult:
        with tracer.span("documents.action_erp", org_unit):
            data = drafts.execute(org_unit, inputs["empreinte"], previous)
        if needs_draft_retry(data):
            return StepResult("a_reprendre", DRAFT_RETRY, data)
        return StepResult("termine", None, data)

    return ProductStep(DRAFT_STEP, send, (DRAFT_RETRY,))
