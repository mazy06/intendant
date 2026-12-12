"""Rapprochement des groupes déclarés avec un export SCIM contrôlé."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from intendant.connaissances.application.results import InputError
from intendant.connaissances.domain.catalog import Directory, Group
from intendant.organisation.public import (
    Directory as OrganisationDirectory,
)
from intendant.organisation.public import (
    DirectoryExport,
    DirectoryImportError,
    DirectorySource,
    GroupMapping,
    OrganisationError,
    build_directory,
)


@dataclass(frozen=True)
class ScimPermissions:
    source: DirectorySource
    mappings: Callable[[], Sequence[GroupMapping]]

    def _load(self) -> tuple[DirectoryExport, Sequence[GroupMapping], OrganisationDirectory]:
        try:
            export = self.source.read()
            mappings = self.mappings()
            directory = build_directory(export, mappings).directory
        except (OrganisationError, DirectoryImportError, OSError):
            raise InputError("export SCIM ou correspondances du pack invalides") from None
        return export, mappings, directory

    def reader(self, identifier: str, *, login: bool) -> tuple[str, str]:
        export, _, directory = self._load()
        user = next(
            (
                user
                for user in export.users
                if user.active
                and (
                    user.user_name.casefold() == identifier.casefold()
                    if login
                    else user.id == identifier
                )
            ),
            None,
        )
        if user is None:
            raise InputError("compte introuvable dans l'annuaire de connaissances")
        member = directory.member(user.user_name)
        return user.id, member.home.value if member else ""

    def read(self) -> Directory:
        export, mappings, directory = self._load()
        active = {user.id for user in export.users if user.active}
        scopes = {mapping.group: mapping.org_unit.value for mapping in mappings}
        return Directory(
            frozenset(unit.value for unit in directory.org_units),
            {
                group.display_name: Group(
                    scopes.get(group.display_name),
                    frozenset(active.intersection(group.user_ids)),
                    bool(group.nested_groups),
                )
                for group in export.groups
            },
        )
