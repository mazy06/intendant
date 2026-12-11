"""Domaine de l'annuaire : UO déduites du mapping, appartenances, rattachement, cohérence."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from intendant.organisation.domain.directory import (
    DirectoryExport,
    DirectoryGroup,
    DirectoryImportError,
    DirectoryUser,
    GroupMapping,
    build_directory,
    home_unit,
)
from intendant.organisation.domain.org_unit import OrgUnitPath

FR_SERVICES = OrgUnitPath("fr/services")
FR_COMPTA = OrgUnitPath("fr/services/compta")
FR_EQUIP = OrgUnitPath("fr/equipements")

pytestmark = pytest.mark.unit


def _user(uid: str, *, active: bool = True) -> DirectoryUser:
    return DirectoryUser(uid, f"{uid}@exemple.test", active)


def _group(gid: str, name: str, *members: str, nested: int = 0) -> DirectoryGroup:
    return DirectoryGroup(gid, name, members, nested)


def _export(users: list[DirectoryUser], groups: list[DirectoryGroup]) -> DirectoryExport:
    return DirectoryExport(tuple(users), tuple(groups))


MAPPINGS = (
    GroupMapping("SERVICES", FR_SERVICES),
    GroupMapping("COMPTA", FR_COMPTA),
    GroupMapping("EQUIP", FR_EQUIP),
)


def test_org_units_are_mapped_units_and_their_ancestors() -> None:
    built = build_directory(
        _export([], [_group("g1", "COMPTA"), _group("g2", "EQUIP")]), MAPPINGS[1:]
    )

    assert [u.value for u in built.directory.org_units] == [
        "fr",
        "fr/equipements",
        "fr/services",
        "fr/services/compta",
    ]


def test_member_belongs_to_the_units_of_all_mapped_groups() -> None:
    export = _export([_user("u1")], [_group("g1", "SERVICES", "u1"), _group("g2", "COMPTA", "u1")])

    member = build_directory(export, MAPPINGS[:2]).directory.member("U1@exemple.test")

    assert member is not None
    assert member.org_units == (FR_SERVICES, FR_COMPTA)
    assert member.home == FR_COMPTA


def test_home_unit_prefers_the_deepest_then_alphabetical_order() -> None:
    assert home_unit([FR_SERVICES, FR_COMPTA]) == FR_COMPTA
    assert home_unit([FR_SERVICES, FR_EQUIP]) == FR_EQUIP


@given(st.permutations([FR_SERVICES, FR_EQUIP, OrgUnitPath("de/equipements"), OrgUnitPath("fr")]))
def test_home_unit_does_not_depend_on_group_order(units: list[OrgUnitPath]) -> None:
    assert home_unit(units) == OrgUnitPath("de/equipements")


def test_inactive_users_and_users_without_mapped_group_are_not_imported() -> None:
    export = _export(
        [_user("u1"), _user("u2", active=False), _user("u3")],
        [_group("g1", "SERVICES", "u1", "u2"), _group("g9", "TOUS", "u1", "u3")],
    )

    built = build_directory(export, MAPPINGS[:1])

    assert [m.user_id for m in built.directory.members] == ["u1"]
    assert (built.inactive, built.unattached) == (1, 1)


def test_nested_groups_are_counted_not_expanded() -> None:
    export = _export([_user("u1")], [_group("g1", "SERVICES", "u1", nested=2)])

    assert build_directory(export, MAPPINGS[:1]).nested_groups_ignored == 2


def test_members_are_sorted_so_the_result_is_deterministic() -> None:
    users = [_user("u2"), _user("u1")]
    export = _export(users, [_group("g1", "SERVICES", "u2", "u1")])

    assert [m.user_id for m in build_directory(export, MAPPINGS[:1]).directory.members] == [
        "u1",
        "u2",
    ]


def test_unknown_member_returns_none() -> None:
    assert build_directory(_export([], []), ()).directory.member("x@exemple.test") is None


def test_directory_contains_its_units_and_their_ancestors_only() -> None:
    directory = build_directory(_export([], [_group("g1", "COMPTA")]), MAPPINGS[1:2]).directory

    assert directory.contains(OrgUnitPath("fr"))
    assert directory.contains(FR_COMPTA)
    assert not directory.contains(FR_EQUIP)


def test_every_inconsistency_is_reported_at_once() -> None:
    export = _export(
        [_user("u1"), _user("u1")],
        [_group("g1", "SERVICES", "u1", "u404"), _group("g2", "SERVICES")],
    )
    mappings = (
        *MAPPINGS[:1],
        GroupMapping("IT", OrgUnitPath("it")),
        GroupMapping("IT", OrgUnitPath("it")),
    )

    with pytest.raises(DirectoryImportError) as raised:
        build_directory(export, mappings)

    problems = raised.value.problems
    assert "utilisateur en double : u1" in problems
    assert "groupe en double : SERVICES" in problems
    assert "groupe associé absent de l'export : IT" in problems
    assert "groupe associé deux fois dans directory.yaml : IT" in problems
    assert "membre inconnu u404 dans le groupe g1" in problems
    assert str(len(problems)) in str(raised.value)


def test_duplicate_user_names_are_rejected_case_insensitively() -> None:
    users = [
        DirectoryUser("u1", "Alice@exemple.test", True),
        DirectoryUser("u2", "alice@exemple.test", True),
    ]

    with pytest.raises(DirectoryImportError, match="identifiant de connexion en double"):
        build_directory(_export(users, []), ())


def test_member_reads_its_units_and_their_descendants_only() -> None:
    export = _export(
        [_user("u1"), _user("u2"), _user("u3", active=False)],
        [_group("g1", "SERVICES", "u1"), _group("g2", "EQUIP", "u2"), _group("g3", "COMPTA", "u3")],
    )
    directory = build_directory(export, MAPPINGS).directory

    assert directory.readable_by("U1@exemple.test") == (FR_SERVICES, FR_COMPTA)
    assert directory.readable_by("u2@exemple.test") == (FR_EQUIP,)
    assert directory.readable_by("u3@exemple.test") == ()
    assert directory.readable_by("inconnu@exemple.test") == ()


@pytest.mark.parametrize(
    ("unit", "other", "expected"),
    [
        ("", "fr/services", True),
        ("fr", "fr/services/compta", True),
        ("fr/services", "fr/services", True),
        ("fr/services", "fr", False),
        ("fr/serv", "fr/services", False),
        ("fr/services", "fr/equipements", False),
    ],
)
def test_unit_contains_itself_and_its_descendants(unit: str, other: str, *, expected: bool) -> None:
    assert OrgUnitPath(unit).contains(OrgUnitPath(other)) is expected
