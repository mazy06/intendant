"""Ports de la configuration hiérarchique."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import AbstractContextManager, contextmanager
from typing import Protocol

from intendant.organisation.domain.configuration import (
    ConfigViolation,
    EffectiveConfiguration,
    Layer,
    MergePolicy,
    PackFile,
)
from intendant.organisation.domain.directory import Directory, DirectoryExport, GroupMapping
from intendant.organisation.domain.org_unit import OrgUnitPath
from intendant.organisation.domain.secrets import SecretReference


class PackSource(Protocol):
    """Lit un pack client : couche de base du produit, couches du groupe et des UO."""

    def base_layer(self) -> Layer:
        """Valeurs par défaut du produit, fusionnées sans contrôle de restriction."""
        ...

    def layers_for(self, org_unit: OrgUnitPath) -> Sequence[Layer]:
        """Couche du groupe puis surcharges existantes de la racine vers `org_unit`.

        Une UO sans fichier hérite de ses ancêtres ; c'est au cas d'usage de vérifier qu'elle
        existe (dans le pack ou l'annuaire). Lève `PackUnreadableError` si un fichier est illisible.
        """
        ...

    def org_units(self) -> Sequence[OrgUnitPath]:
        """Toutes les UO déclarées dans le pack, groupe exclu."""
        ...

    def files(self) -> Sequence[PackFile]:
        """`pack.yaml` puis chaque fichier de surcharge, triés par chemin."""
        ...

    def directory_mappings(self) -> Sequence[GroupMapping]:
        """Mapping groupe d'annuaire → UO du fichier que `pack.yaml` nomme (`directory`)."""
        ...


class DirectorySource(Protocol):
    """Export d'un annuaire (SCIM 2.0) : entrée non fiable."""

    def read(self) -> DirectoryExport:
        """Lève `DirectoryImportError` si l'export est illisible ou mal formé."""
        ...


class DirectoryRepository(Protocol):
    """Dernier annuaire importé. Contient des données personnelles : jamais dans Git."""

    def load(self) -> Directory | None:
        """`None` si aucun annuaire n'a encore été importé."""
        ...

    def save(self, directory: Directory) -> None:
        """Remplace l'instantané d'un bloc : un échec laisse le précédent intact."""
        ...


class PackSchema(Protocol):
    """Valide les fichiers d'un pack contre le schéma de la version qu'il déclare."""

    def check(self, files: Sequence[PackFile]) -> tuple[ConfigViolation, ...]:
        """Violations du schéma : fichier, chemin du paramètre, règle violée."""
        ...


class PackRule(Protocol):
    """Règle d'un produit sur la configuration effective d'une UO, que la politique de
    fusion ne sait pas exprimer (règle fixe, cohérence entre paramètres). Branchée par la
    racine de composition ; `intendant pack validate` l'applique à chaque UO, groupe compris."""

    def check(self, configuration: EffectiveConfiguration) -> tuple[ConfigViolation, ...]:
        """Violations : fichier qui a fixé la valeur fautive, chemin et raison."""
        ...


class SecretResolver(Protocol):
    """Résout une référence de secret ; ne journalise ni ne recopie jamais la valeur."""

    def resolve(self, reference: SecretReference) -> str:
        """Lève `SecretNotFoundError` si le secret n'existe pas ou n'est pas accessible."""
        ...


class MergePolicyProvider(Protocol):
    """Fournit la politique de fusion versionnée du produit."""

    def load(self) -> MergePolicy: ...


class AuditTrail(Protocol):
    """Journal d'audit, acteur et produit déjà fixés par la racine de composition.

    N'accepte que des identifiants techniques et des compteurs ; jamais un identifiant de
    connexion, un nom ou une valeur de secret.
    """

    def record(
        self,
        action: str,
        org_unit: str,
        *,
        outcome: str,
        details: Mapping[str, int] | None = None,
    ) -> None:
        """Lève `AuditUnavailableError` si l'événement n'a pas pu être écrit."""
        ...


class Tracer(Protocol):
    """Trace d'un traitement, avec l'UO (`""` pour le groupe) et le produit en attributs."""

    def span(self, name: str, org_unit: str) -> AbstractContextManager[None]: ...


class _NoTracing:
    """Traceur neutre, par défaut des cas d'usage hors racine de composition."""

    @contextmanager
    def span(self, name: str, org_unit: str) -> Iterator[None]:  # noqa: ARG002 (port)
        yield


NO_TRACING: Tracer = _NoTracing()
