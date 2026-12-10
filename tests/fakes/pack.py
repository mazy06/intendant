"""Faux adaptateurs en mémoire des ports de configuration."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from plateforme.organisation.application.errors import UnknownOrgUnitError
from plateforme.organisation.domain.configuration import ConfigValue, Layer, MergePolicy
from plateforme.organisation.domain.org_unit import OrgUnitPath

BASE_SOURCE = "produit/defaults.yaml"
GROUP_SOURCE = "pack.yaml"


def overlay_source(org_unit: OrgUnitPath, *, has_children: bool) -> str:
    """Nom du fichier d'une surcharge, selon la convention du pack."""
    return (
        f"overlays/{org_unit.value}/_entite.yaml"
        if has_children
        else f"overlays/{org_unit.value}.yaml"
    )


class InMemoryPackSource:
    def __init__(
        self,
        base: Mapping[str, ConfigValue],
        group: Mapping[str, ConfigValue],
        overlays: Mapping[str, Mapping[str, ConfigValue] | None],
    ) -> None:
        """`overlays` : chemin d'UO → valeurs, ou `None` pour une UO sans fichier."""
        self._base = base
        self._group = group
        self._overlays = {OrgUnitPath(k): v for k, v in overlays.items()}

    def base_layer(self) -> Layer:
        return Layer(BASE_SOURCE, self._base)

    def layers_for(self, org_unit: OrgUnitPath) -> Sequence[Layer]:
        if org_unit.value and org_unit not in self._overlays:
            raise UnknownOrgUnitError(org_unit.value)
        layers = [Layer(GROUP_SOURCE, self._group)]
        for unit in org_unit.lineage():
            values = self._overlays.get(unit)
            if values is not None:
                layers.append(
                    Layer(overlay_source(unit, has_children=self._has_children(unit)), values)
                )
        return layers

    def org_units(self) -> Sequence[OrgUnitPath]:
        return sorted(self._overlays, key=lambda u: u.value)

    def _has_children(self, unit: OrgUnitPath) -> bool:
        return any(other.value.startswith(f"{unit.value}/") for other in self._overlays)


class FixedMergePolicyProvider:
    def __init__(self, policy: MergePolicy) -> None:
        self._policy = policy

    def load(self) -> MergePolicy:
        return self._policy
