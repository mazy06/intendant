"""Génération du groupe fictif : volumes, personas, reproductibilité, vérité terrain."""

from __future__ import annotations

from collections import Counter

import pytest

from intendant.demo.domain.generator import generate
from intendant.demo.domain.identifiers import iban_is_valid, luhn_is_valid
from intendant.demo.domain.model import DemoDataset
from intendant.demo.domain.profiles import PROFILES, UnknownProfileError, profile

pytestmark = pytest.mark.unit

ETI = profile("eti-standard")


@pytest.fixture(scope="module")
def dataset() -> DemoDataset:
    return generate(ETI, seed=42)


def test_standard_profile_has_about_1500_employees_in_3_bus(dataset: DemoDataset) -> None:
    assert len(dataset.users) == 1500
    groups = {g.display_name for g in dataset.groups}
    assert {"GRP-FR-EQUIPEMENTS", "GRP-FR-SERVICES", "GRP-DE-EQUIPEMENTS"} <= groups


def test_proportions_of_inactive_and_headquarters_staff(dataset: DemoDataset) -> None:
    inactive = sum(not u.active for u in dataset.users)
    unattached = sum(not set(u.groups) - {"GRP-TOUS-SALARIES"} for u in dataset.users)
    assert 30 <= inactive <= 60
    assert 120 <= unattached <= 180


def test_existing_demo_personas_are_kept(dataset: DemoDataset) -> None:
    users = {u.user_name: u for u in dataset.users}
    assert set(users["bruno.petit@exemple-industries.test"].groups) >= {
        "GRP-FR-SERVICES",
        "GRP-FR-EQUIPEMENTS",
    }
    assert users["alice.martin@exemple-industries.test"].id == "u-001"
    assert users["david.roux@exemple-industries.test"].active is False


def test_user_names_are_unique_ascii_and_in_the_reserved_domain(dataset: DemoDataset) -> None:
    names = [u.user_name for u in dataset.users]
    assert len(set(names)) == len(names)
    assert all(n.isascii() for n in names)
    assert {name for name in names if not name.endswith("@exemple-industries.test")} == {
        "admin@intendant.test"
    }


def test_german_bu_staff_have_german_names(dataset: DemoDataset) -> None:
    german = [u for u in dataset.users if "GRP-DE-EQUIPEMENTS" in u.groups]
    assert german
    assert all(u.language == "de" for u in german)


def test_same_seed_same_data_other_seed_other_data() -> None:
    first, again, other = (generate(ETI, seed=seed) for seed in (42, 42, 43))

    assert first == again
    assert first.users != other.users


def test_suppliers_have_valid_fictitious_identifiers(dataset: DemoDataset) -> None:
    countries = Counter(s.country for s in dataset.suppliers)
    assert countries["FR"] > 0
    assert countries["DE"] > 0
    for supplier in dataset.suppliers:
        assert supplier.fictitious
        assert iban_is_valid(supplier.iban)
        if supplier.country == "FR":
            assert supplier.siren is not None
            assert luhn_is_valid(supplier.siren)
    assert len({s.name for s in dataset.suppliers}) == len(dataset.suppliers)


def test_reference_data_is_complete(dataset: DemoDataset) -> None:
    assert dataset.customers
    assert dataset.products
    scopes = {a.scope for a in dataset.accounts}
    assert scopes == {"groupe", "exemple-france", "exemple-deutschland"}
    local = [a for a in dataset.accounts if a.scope != "groupe"]
    group_numbers = {a.number for a in dataset.accounts if a.scope == "groupe"}
    assert all(a.group_account in group_numbers for a in local)
    assert {r.currency for r in dataset.exchange_rates} >= {"USD", "GBP", "CHF"}


def test_expected_rights_follow_groups_and_descendants(dataset: DemoDataset) -> None:
    rights = dict(dataset.expected_rights)
    assert rights["bruno.petit@exemple-industries.test"] == (
        "exemple-france/bu-equipements",
        "exemple-france/bu-services",
        "exemple-france/bu-services/comptabilite",
    )
    assert rights["david.roux@exemple-industries.test"] == ()
    assert rights["emma.klein@exemple-industries.test"] == ()
    assert rights["admin@intendant.test"] == (
        "exemple-deutschland",
        "exemple-deutschland/bu-equipements",
        "exemple-france",
        "exemple-france/bu-equipements",
        "exemple-france/bu-services",
        "exemple-france/bu-services/comptabilite",
    )


def test_small_company_profile_has_a_single_french_entity() -> None:
    small = generate(profile("petite-pme"), seed=1)
    assert len(small.users) == PROFILES["petite-pme"].employees
    assert {s.country for s in small.suppliers} == {"FR"}
    assert {a.scope for a in small.accounts} == {"groupe", "exemple-pme"}


def test_unknown_profile_is_refused() -> None:
    with pytest.raises(UnknownProfileError, match="eti-standard, petite-pme"):
        profile("geant")
