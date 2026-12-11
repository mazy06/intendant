"""Adaptateur du port `ApprovalPolicySource` de l'orchestration : plafond d'approbation
automatique de l'UO, lu dans sa configuration effective."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from intendant.organisation.application.configuration import ResolveEffectiveConfiguration
from intendant.organisation.application.errors import OrganisationError
from intendant.organisation.domain.org_unit import InvalidOrgUnitPathError, OrgUnitPath
from intendant.socle.orchestration.public import PolicyUnavailableError

MAX_AUTO_AMOUNT = "products.documents.max_auto_amount"


class PackApprovalPolicy:
    def __init__(self, resolve: ResolveEffectiveConfiguration) -> None:
        self._resolve = resolve

    def ceiling_for(self, org_unit: str) -> Decimal:
        """Sans plafond configuré, 0 : toute dépense passe par un humain."""
        try:
            resolution = self._resolve.execute(OrgUnitPath(org_unit))
        except (OrganisationError, InvalidOrgUnitPathError) as error:
            raise PolicyUnavailableError(str(error)) from error
        if resolution.violations:
            raise PolicyUnavailableError("pack invalide, voir `intendant pack validate`")
        try:
            return Decimal(str(resolution.configuration.values.get(MAX_AUTO_AMOUNT, 0)))
        except InvalidOperation:
            raise PolicyUnavailableError(f"{MAX_AUTO_AMOUNT} : nombre attendu") from None
