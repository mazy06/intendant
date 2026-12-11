"""Adaptateur du port `LlmPolicySource` de la passerelle : règles LLM de la configuration
effective d'une UO (modèle par défaut, modèle imposé aux tâches sensibles, budgets)."""

from __future__ import annotations

from decimal import Decimal

from intendant.organisation.application.configuration import ResolveEffectiveConfiguration
from intendant.organisation.application.errors import OrganisationError
from intendant.organisation.domain.org_unit import InvalidOrgUnitPathError, OrgUnitPath
from intendant.socle.llm.public import PolicyUnavailableError, UnitLlmPolicy

DEFAULT_MODEL = "llm.default"
SENSITIVE_MODEL = "llm.sensitive_tasks"
MONTHLY_BUDGET = "budgets.llm_monthly_eur"


class PackLlmPolicy:
    """Résout l'UO et chacun de ses ancêtres : O(P) résolutions pour P niveaux."""

    def __init__(self, resolve: ResolveEffectiveConfiguration) -> None:
        self._resolve = resolve

    def policy_for(self, org_unit: str) -> UnitLlmPolicy:
        try:
            path = OrgUnitPath(org_unit)
            lineage = (OrgUnitPath(""), *path.lineage())
            resolutions = [self._resolve.execute(unit) for unit in lineage]
        except (OrganisationError, InvalidOrgUnitPathError) as error:
            raise PolicyUnavailableError(str(error)) from error
        if any(resolution.violations for resolution in resolutions):
            raise PolicyUnavailableError("pack invalide, voir `intendant pack validate`")
        values = resolutions[-1].configuration.values
        sensitive = values.get(SENSITIVE_MODEL)
        return UnitLlmPolicy(
            org_unit=org_unit,
            default_model=str(values[DEFAULT_MODEL]),
            sensitive_model=str(sensitive) if sensitive is not None else None,
            budgets=tuple(
                (unit.value, Decimal(str(r.configuration.values.get(MONTHLY_BUDGET, 0))))
                for unit, r in zip(lineage, resolutions, strict=True)
            ),
        )
