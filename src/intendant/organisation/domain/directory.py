"""Annuaire de l'organisation : UO et appartenances déduites d'un export d'annuaire.

Données personnelles minimisées : un membre n'est que son identifiant SCIM, son identifiant
de connexion et ses UO. Les messages d'erreur citent les identifiants SCIM, jamais un nom.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from intendant.organisation.domain.org_unit import OrgUnitPath


class DirectoryImportError(ValueError):
    """Export d'annuaire inutilisable ; `problems` les liste tous."""

    def __init__(self, problems: Sequence[str]) -> None:
        self.problems = tuple(problems)
        super().__init__(f"{len(self.problems)} erreur(s) d'annuaire : " + " ; ".join(problems))


@dataclass(frozen=True, slots=True)
class DirectoryUser:
    id: str
    user_name: str
    active: bool


@dataclass(frozen=True, slots=True)
class DirectoryGroup:
    """`user_ids` : membres utilisateurs ; `nested_groups` : membres de type groupe (ignorés)."""

    id: str
    display_name: str
    user_ids: tuple[str, ...]
    nested_groups: int = 0


@dataclass(frozen=True, slots=True)
class DirectoryExport:
    users: tuple[DirectoryUser, ...]
    groups: tuple[DirectoryGroup, ...]


@dataclass(frozen=True, slots=True)
class GroupMapping:
    """Un groupe de l'annuaire (son nom affiché) donne une UO."""

    group: str
    org_unit: OrgUnitPath


@dataclass(frozen=True, slots=True)
class Member:
    user_id: str
    user_name: str
    org_units: tuple[OrgUnitPath, ...]
    home: OrgUnitPath


@dataclass(frozen=True, slots=True)
class Directory:
    """UO triées (ancêtres compris), membres triés par identifiant SCIM.

    Le tri rend deux imports du même export égaux, donc l'import idempotent.
    """

    org_units: tuple[OrgUnitPath, ...]
    members: tuple[Member, ...]

    def contains(self, org_unit: OrgUnitPath) -> bool:
        return org_unit in self.org_units

    def member(self, user_name: str) -> Member | None:
        wanted = user_name.casefold()
        return next((m for m in self.members if m.user_name.casefold() == wanted), None)

    def readable_by(self, user_name: str) -> tuple[OrgUnitPath, ...]:
        """UO qu'un membre actif peut consulter : les siennes et leurs descendantes.

        Complexité : O(U x A) pour U UO de l'annuaire et A appartenances du membre.
        """
        member = self.member(user_name)
        if member is None:
            return ()
        return tuple(u for u in self.org_units if any(m.contains(u) for m in member.org_units))


@dataclass(frozen=True, slots=True)
class DirectoryBuild:
    directory: Directory
    inactive: int
    unattached: int
    nested_groups_ignored: int


def home_unit(org_units: Iterable[OrgUnitPath]) -> OrgUnitPath:
    """UO de rattachement : la plus profonde, puis la première dans l'ordre alphabétique."""
    return min(org_units, key=lambda unit: (-len(unit.segments), unit.value))


def build_directory(export: DirectoryExport, mappings: Sequence[GroupMapping]) -> DirectoryBuild:
    """Construit l'annuaire, ou lève `DirectoryImportError` avec toutes les incohérences.

    Complexité : O(G x M + U log U) pour G groupes de M membres et U utilisateurs.
    """
    _check(export, mappings)
    unit_of_group = {m.group: m.org_unit for m in mappings}
    units_of_user: dict[str, set[OrgUnitPath]] = {}
    for group in export.groups:
        unit = unit_of_group.get(group.display_name)
        if unit is not None:
            for user_id in group.user_ids:
                units_of_user.setdefault(user_id, set()).add(unit)
    active = [u for u in export.users if u.active]
    members = tuple(
        Member(user.id, user.user_name, tuple(sorted(units, key=_order)), home_unit(units))
        for user in sorted(active, key=lambda u: u.id)
        if (units := units_of_user.get(user.id))
    )
    org_units = {a for unit in unit_of_group.values() for a in unit.lineage()}
    return DirectoryBuild(
        directory=Directory(tuple(sorted(org_units, key=_order)), members),
        inactive=len(export.users) - len(active),
        unattached=len(active) - len(members),
        nested_groups_ignored=sum(g.nested_groups for g in export.groups),
    )


def _order(unit: OrgUnitPath) -> str:
    return unit.value


def _check(export: DirectoryExport, mappings: Sequence[GroupMapping]) -> None:
    problems = [
        *(f"utilisateur en double : {i}" for i in _duplicates(u.id for u in export.users)),
        *_duplicate_user_names(export.users),
        *(f"groupe en double : {n}" for n in _duplicates(g.display_name for g in export.groups)),
        *(
            f"groupe associé deux fois dans directory.yaml : {n}"
            for n in _duplicates(m.group for m in mappings)
        ),
    ]
    group_names = {g.display_name for g in export.groups}
    problems += [
        f"groupe associé absent de l'export : {name}"
        for name in sorted({m.group for m in mappings} - group_names)
    ]
    user_ids = {u.id for u in export.users}
    problems += [
        f"membre inconnu {user_id} dans le groupe {group.id}"
        for group in export.groups
        for user_id in group.user_ids
        if user_id not in user_ids
    ]
    if problems:
        raise DirectoryImportError(problems)


def _duplicates(values: Iterable[str]) -> list[str]:
    return sorted(value for value, count in Counter(values).items() if count > 1)


def _duplicate_user_names(users: Sequence[DirectoryUser]) -> list[str]:
    """Doublons d'identifiant de connexion, sans casse ; cités par identifiants SCIM."""
    by_name: dict[str, list[str]] = {}
    for user in users:
        by_name.setdefault(user.user_name.casefold(), []).append(user.id)
    return [
        f"identifiant de connexion en double (utilisateurs {', '.join(sorted(ids))})"
        for ids in by_name.values()
        if len(set(ids)) > 1
    ]
