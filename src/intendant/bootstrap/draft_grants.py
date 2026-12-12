"""Raccorde la politique du pack et les demandes au traitement S19."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from intendant.documents.application.draft_requests import DraftMode, DraftPolicy, DraftVersion
from intendant.documents.application.drafts import DRAFT_STEP
from intendant.documents.domain.draft import DraftError
from intendant.documents.infrastructure.draft_grants import SqliteDraftGrants
from intendant.organisation.public import (
    OrganisationError,
    OrgUnitPath,
    ResolveEffectiveConfiguration,
)


@dataclass(frozen=True, slots=True)
class PackDraftPolicy:
    resolve: ResolveEffectiveConfiguration

    def __call__(self, unit: str) -> DraftPolicy:
        resolution = self.resolve.execute(OrgUnitPath(unit))
        if resolution.violations:
            raise OrganisationError("configuration des demandes de brouillon invalide")
        values = resolution.configuration.values
        mode = values.get("products.documents.mcp_draft_mode")
        role = values.get("products.documents.mcp_draft_role")
        selected: DraftMode | None = None
        if mode == "direct":
            selected = "direct"
        elif mode == "validation":
            selected = "validation"
        return DraftPolicy(selected, role if isinstance(role, str) else "")


def draft_store(pack: Path) -> SqliteDraftGrants:
    return SqliteDraftGrants(pack / ".intendant" / "draft-grants.sqlite")


def draft_clients(env: Mapping[str, str]) -> frozenset[str]:
    return frozenset(env.get("INTENDANT_MCP_DRAFT_CLIENTS", "").split())


@dataclass(frozen=True, slots=True)
class DraftGate:
    policy: PackDraftPolicy
    store: SqliteDraftGrants
    clients: frozenset[str]

    def __call__(self, unit: str, ref: str, piece: Mapping[str, Any]) -> bool:
        version = piece["validation"].get("version")
        try:
            policy = self.policy(unit)
            if policy.mode is None:
                previous = piece.get(DRAFT_STEP, {})
                return previous.get("statut") != "attente_demande" and not previous.get(
                    "mcp_managed", False
                )
            grant = (
                self.store.get(DraftVersion(unit, ref, version)) if type(version) is int else None
            )
        except (OrganisationError, OSError):
            raise DraftError("demande_brouillon_indisponible") from None
        return bool(
            policy.role
            and grant
            and grant.state == "autorisee"
            and grant.client in self.clients
            and (policy.mode == "direct" or grant.reviewed)
        )
