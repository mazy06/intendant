from __future__ import annotations

import pytest

from intendant.organisation.application.configuration import (
    ResolveEffectiveConfiguration,
    ValidatePack,
)
from intendant.organisation.application.errors import UnknownOrgUnitError
from intendant.organisation.domain.configuration import ConfigViolation, EffectiveConfiguration
from intendant.organisation.domain.org_unit import OrgUnitPath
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


class _NoSpanishRule:
    """Règle d'un produit : refuse la langue espagnole, depuis le fichier qui la fixe."""

    def check(self, configuration: EffectiveConfiguration) -> tuple[ConfigViolation, ...]:
        if configuration.values.get("locale.language") != "es":
            return ()
        source = configuration.origin("locale.language")
        return (ConfigViolation(source, "locale.language", "langue non prise en charge"),)


def test_validate_applies_product_rules_to_each_org_unit_once() -> None:
    pack = InMemoryPackSource(
        {},
        {},
        {
            "exemple-espana": {"locale": {"language": "es"}},
            "exemple-espana/bu-services": {},
        },
    )

    violations = ValidatePack(pack, POLICY, FixedPackSchema(), rules=(_NoSpanishRule(),)).execute()

    assert [(v.source, v.path, v.reason) for v in violations] == [
        ("overlays/exemple-espana/_entite.yaml", "locale.language", "langue non prise en charge")
    ]


def test_product_rules_run_only_on_a_well_typed_pack() -> None:
    schema_error = ConfigViolation("pack.yaml", "locale", "section attendue")
    pack = InMemoryPackSource({}, {"locale": {"language": "es"}}, {})

    violations = ValidatePack(
        pack, POLICY, FixedPackSchema(schema_error), rules=(_NoSpanishRule(),)
    ).execute()

    assert violations == (schema_error,)
