"""Ports de la configuration hiérarchique."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from morphic.organisation.domain.configuration import ConfigViolation, Layer, MergePolicy, PackFile
from morphic.organisation.domain.org_unit import OrgUnitPath
from morphic.organisation.domain.secrets import SecretReference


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

    def files(self) -> Sequence[PackFile]:
        """`pack.yaml` puis chaque fichier de surcharge, triés par chemin."""
        ...


class PackSchema(Protocol):
    """Valide les fichiers d'un pack contre le schéma de la version qu'il déclare."""

    def check(self, files: Sequence[PackFile]) -> tuple[ConfigViolation, ...]:
        """Violations du schéma : fichier, chemin du paramètre, règle violée."""
        ...


class SecretResolver(Protocol):
    """Résout une référence de secret ; ne journalise ni ne recopie jamais la valeur."""

    def resolve(self, reference: SecretReference) -> str:
        """Lève `SecretNotFoundError` si le secret n'existe pas ou n'est pas accessible."""
        ...


class MergePolicyProvider(Protocol):
    """Fournit la politique de fusion versionnée du produit."""

    def load(self) -> MergePolicy: ...
