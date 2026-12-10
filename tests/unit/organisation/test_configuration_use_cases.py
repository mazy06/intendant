from __future__ import annotations

import pytest

from morphic.organisation.application.configuration import (
    ResolveEffectiveConfiguration,
    ValidatePack,
)
from morphic.organisation.application.errors import UnknownOrgUnitError
from morphic.organisation.domain.org_unit import OrgUnitPath
from tests.builders.configuration import policy
from tests.fakes.pack import FixedMergePolicyProvider, FixedPackSchema, InMemoryPackSource

pytestmark = pytest.mark.unit

POLICY = FixedMergePolicyProvider(policy(**{"products.documents.max_auto_amount": "plafond"}))


def _pack() -> InMemoryPackSource:
    group = {"products": {"documents": {"max_auto_amount": 5000}}, "locale": {"language": "fr"}}
    tree = {
        "exemple-france": {},
        "exemple-france/bu-services": {},
        "exemple-deutschland": {"locale": {"language": "de"}},
    }
    return InMemoryPackSource({}, group, tree)


def test_resolve_uses_only_the_lineage_of_the_org_unit() -> None:
    resolution = ResolveEffectiveConfiguration(_pack(), POLICY).execute(
        OrgUnitPath("exemple-france/bu-services")
    )

    assert resolution.configuration.value("locale.language") == "fr"


def test_resolve_unknown_org_unit_raises() -> None:
    with pytest.raises(UnknownOrgUnitError):
        ResolveEffectiveConfiguration(_pack(), POLICY).execute(OrgUnitPath("exemple-italia"))


def test_validate_returns_nothing_for_a_valid_pack() -> None:
    assert ValidatePack(_pack(), POLICY, FixedPackSchema()).execute() == ()


def test_validate_reports_a_violation_once_even_if_the_entity_has_several_children() -> None:
    pack = InMemoryPackSource(
        {},
        {"products": {"documents": {"max_auto_amount": 5000}}},
        {
            "exemple-france": {"products": {"documents": {"max_auto_amount": 9000}}},
            "exemple-france/bu-services": {},
            "exemple-france/bu-equipements": {},
        },
    )

    violations = ValidatePack(pack, POLICY, FixedPackSchema()).execute()

    assert [(v.source, v.path) for v in violations] == [
        ("overlays/exemple-france/_entite.yaml", "products.documents.max_auto_amount")
    ]


def test_validate_checks_the_group_itself() -> None:
    pack = InMemoryPackSource(
        {"security": {"audit": True}, "locked": ["security.audit"]},
        {"security": {"audit": False}},
        {},
    )

    assert [
        (v.source, v.path) for v in ValidatePack(pack, POLICY, FixedPackSchema()).execute()
    ] == [("pack.yaml", "security.audit")]
