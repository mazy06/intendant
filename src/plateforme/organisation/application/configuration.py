"""Cas d'usage : configuration effective d'une UO et validation d'un pack."""

from __future__ import annotations

from dataclasses import dataclass

from plateforme.organisation.application.ports import MergePolicyProvider, PackSource
from plateforme.organisation.domain.configuration import (
    ConfigViolation,
    Resolution,
    resolve_effective_configuration,
)
from plateforme.organisation.domain.org_unit import OrgUnitPath


@dataclass(frozen=True, slots=True)
class ResolveEffectiveConfiguration:
    pack: PackSource
    policies: MergePolicyProvider

    def execute(self, org_unit: OrgUnitPath) -> Resolution:
        return resolve_effective_configuration(
            self.pack.base_layer(), self.pack.layers_for(org_unit), self.policies.load()
        )


@dataclass(frozen=True, slots=True)
class ValidatePack:
    pack: PackSource
    policies: MergePolicyProvider

    def execute(self) -> tuple[ConfigViolation, ...]:
        """Toutes les surcharges interdites du pack, sans doublon, triées par fichier.

        Chaque UO est résolue, groupe compris : une violation d'une entité apparaît chez
        tous ses descendants, d'où la déduplication. Complexité : O(U x P) pour U UO
        et P profondeur de l'arbre, négligeable à l'échelle d'un groupe (dizaines d'UO).
        """
        policy = self.policies.load()
        base = self.pack.base_layer()
        units = [OrgUnitPath(""), *self.pack.org_units()]
        found = {
            violation
            for unit in units
            for violation in resolve_effective_configuration(
                base, self.pack.layers_for(unit), policy
            ).violations
        }
        return tuple(sorted(found, key=lambda v: (v.source, v.path)))


@dataclass(frozen=True, slots=True)
class PackServices:
    """Cas d'usage d'un pack, construits par la racine de composition."""

    resolve: ResolveEffectiveConfiguration
    validate: ValidatePack
