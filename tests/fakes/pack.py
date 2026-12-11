"""Faux adaptateurs en mémoire des ports de configuration."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from intendant.organisation.application.errors import SecretNotFoundError
from intendant.organisation.domain.configuration import (
    ConfigValue,
    ConfigViolation,
    Layer,
    MergePolicy,
    PackFile,
)
from intendant.organisation.domain.directory import Directory, DirectoryExport, GroupMapping
from intendant.organisation.domain.org_unit import OrgUnitPath
from intendant.organisation.domain.secrets import SecretReference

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
        header: Mapping[str, ConfigValue] | None = None,
        mappings: Sequence[GroupMapping] = (),
    ) -> None:
        """`overlays` : chemin d'UO → valeurs, ou `None` pour une UO sans fichier.

        `header` : clés de `pack.yaml` hors `defaults` (par défaut, version de schéma 1).
        """
        self._header = {"schema_version": 1} if header is None else header
        self._mappings = tuple(mappings)
        self._base = base
        self._group = group
        self._overlays = {OrgUnitPath(k): v for k, v in overlays.items()}

    def base_layer(self) -> Layer:
        return Layer(BASE_SOURCE, self._base)

    def layers_for(self, org_unit: OrgUnitPath) -> Sequence[Layer]:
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

    def files(self) -> Sequence[PackFile]:
        overlays = [
            PackFile(
                overlay_source(unit, has_children=self._has_children(unit)), "overlay", values, unit
            )
            for unit, values in self._overlays.items()
            if values is not None
        ]
        pack = PackFile(GROUP_SOURCE, "pack", {**self._header, "defaults": self._group})
        return [pack, *sorted(overlays, key=lambda f: f.source)]

    def directory_mappings(self) -> Sequence[GroupMapping]:
        return self._mappings

    def _has_children(self, unit: OrgUnitPath) -> bool:
        return any(other.value.startswith(f"{unit.value}/") for other in self._overlays)


class FixedMergePolicyProvider:
    def __init__(self, policy: MergePolicy) -> None:
        self._policy = policy

    def load(self) -> MergePolicy:
        return self._policy


class InMemorySecretResolver:
    """Coffre en mémoire : référence textuelle (`env://X`) → valeur."""

    def __init__(self, secrets: Mapping[str, str]) -> None:
        self._secrets = secrets

    def resolve(self, reference: SecretReference) -> str:
        try:
            return self._secrets[str(reference)]
        except KeyError:
            raise SecretNotFoundError(f"secret introuvable : {reference}") from None


class FixedPackSchema:
    """Schéma qui renvoie des violations prédéfinies et mémorise les fichiers reçus."""

    def __init__(self, *violations: ConfigViolation) -> None:
        self._violations = violations
        self.received: list[PackFile] = []

    def check(self, files: Sequence[PackFile]) -> tuple[ConfigViolation, ...]:
        self.received = list(files)
        return self._violations


class InMemoryDirectorySource:
    """Export d'annuaire fourni tel quel."""

    def __init__(self, export: DirectoryExport) -> None:
        self._export = export

    def read(self) -> DirectoryExport:
        return self._export


class InMemoryDirectoryRepository:
    """Instantané d'annuaire en mémoire ; compte les écritures pour vérifier l'idempotence."""

    def __init__(self, directory: Directory | None = None) -> None:
        self._directory = directory
        self.saves = 0

    def load(self) -> Directory | None:
        return self._directory

    def save(self, directory: Directory) -> None:
        self._directory = directory
        self.saves += 1
