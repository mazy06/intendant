"""Ports de la configuration hiérarchique."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from plateforme.organisation.domain.configuration import Layer, MergePolicy
from plateforme.organisation.domain.org_unit import OrgUnitPath


class PackSource(Protocol):
    """Lit un pack client : couche de base du produit, couches du groupe et des UO."""

    def base_layer(self) -> Layer:
        """Valeurs par défaut du produit, fusionnées sans contrôle de restriction."""
        ...

    def layers_for(self, org_unit: OrgUnitPath) -> Sequence[Layer]:
        """Couche du groupe puis surcharges de la racine vers `org_unit`.

        Lève `UnknownOrgUnitError` si l'UO n'existe pas dans le pack,
        `PackUnreadableError` si un fichier est illisible.
        """
        ...

    def org_units(self) -> Sequence[OrgUnitPath]:
        """Toutes les UO déclarées dans le pack, groupe exclu."""
        ...


class MergePolicyProvider(Protocol):
    """Fournit la politique de fusion versionnée du produit."""

    def load(self) -> MergePolicy: ...
