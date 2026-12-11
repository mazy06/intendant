from __future__ import annotations

import pytest

from intendant.organisation.domain.configuration import resolve_effective_configuration
from tests.builders.configuration import BASE, BU, ENTITE, GROUPE, layer, policy

pytestmark = pytest.mark.unit


def test_lowest_layer_wins_and_origin_is_recorded() -> None:
    result = resolve_effective_configuration(
        layer(BASE),
        [layer(GROUPE, locale={"language": "fr"}), layer(ENTITE, locale={"language": "de"})],
        policy(),
    )

    assert result.configuration.value("locale.language") == "de"
    assert result.configuration.origin("locale.language") == ENTITE
    assert result.violations == ()


def test_value_not_overridden_keeps_its_origin() -> None:
    result = resolve_effective_configuration(
        layer(BASE, llm={"default": "petit-modele"}),
        [layer(GROUPE), layer(ENTITE, locale={"language": "de"})],
        policy(),
    )

    assert result.configuration.value("llm.default") == "petit-modele"
    assert result.configuration.origin("llm.default") == BASE


def test_nested_values_are_merged_key_by_key() -> None:
    result = resolve_effective_configuration(
        layer(BASE),
        [
            layer(GROUPE, locale={"language": "fr", "currency": "EUR"}),
            layer(ENTITE, locale={"language": "de"}),
        ],
        policy(),
    )

    assert result.configuration.value("locale") == {"language": "de", "currency": "EUR"}


def test_list_is_appended_without_duplicates() -> None:
    result = resolve_effective_configuration(
        layer(BASE),
        [layer(GROUPE, sources=["intranet", "wiki"]), layer(BU, sources=["wiki", "intranet-bu"])],
        policy(sources="liste_ajout"),
    )

    assert result.configuration.value("sources") == ["intranet", "wiki", "intranet-bu"]
    assert result.applied_overrides == {"sources": BU}


def test_list_is_replaced_when_explicitly_requested() -> None:
    result = resolve_effective_configuration(
        layer(BASE),
        [layer(GROUPE, sources=["intranet"]), layer(BU, sources={"$replace": ["intranet-bu"]})],
        policy(sources="liste_ajout"),
    )

    assert result.configuration.value("sources") == ["intranet-bu"]


def test_group_layer_may_override_product_defaults_freely() -> None:
    result = resolve_effective_configuration(
        layer(BASE, budgets={"llm_monthly_eur": 100}),
        [layer(GROUPE, budgets={"llm_monthly_eur": 1000})],
        policy(**{"budgets.llm_monthly_eur": "budget"}),
    )

    assert result.configuration.value("budgets.llm_monthly_eur") == 1000
    assert result.violations == ()


def test_value_locked_by_product_defaults_cannot_be_changed_by_the_group() -> None:
    result = resolve_effective_configuration(
        layer(BASE, security={"audit": True}, locked=["security.audit"]),
        [layer(GROUPE, security={"audit": False})],
        policy(),
    )

    assert [(v.source, v.path) for v in result.violations] == [(GROUPE, "security.audit")]
    assert result.configuration.value("security.audit") is True


def test_lock_declared_inside_a_section_is_relative_to_that_section() -> None:
    result = resolve_effective_configuration(
        layer(BASE),
        [
            layer(GROUPE, security={"retention_days": 30, "locked": ["retention_days"]}),
            layer(BU, security={"retention_days": 10}),
        ],
        policy(),
    )

    assert [(v.source, v.path) for v in result.violations] == [(BU, "security.retention_days")]


def test_restating_a_locked_value_unchanged_is_allowed() -> None:
    result = resolve_effective_configuration(
        layer(BASE, security={"audit": True}, locked=["security.audit"]),
        [layer(GROUPE, security={"audit": True})],
        policy(),
    )

    assert result.violations == ()


def test_replacing_a_section_by_a_scalar_is_a_violation() -> None:
    result = resolve_effective_configuration(
        layer(BASE), [layer(GROUPE, locale={"language": "fr"}), layer(BU, locale="de")], policy()
    )

    assert [(v.source, v.path) for v in result.violations] == [(BU, "locale")]


def test_unknown_path_raises_key_error() -> None:
    result = resolve_effective_configuration(layer(BASE), [layer(GROUPE)], policy())

    with pytest.raises(KeyError):
        result.configuration.value("absent.parametre")


def test_value_restated_by_a_lower_layer_takes_that_layer_as_origin() -> None:
    result = resolve_effective_configuration(
        layer(BASE, locale={"currency": "EUR"}),
        [layer(GROUPE, locale={"currency": "EUR"})],
        policy(),
    )

    assert result.configuration.origin("locale.currency") == GROUPE
    assert result.applied_overrides == {}


def test_override_origin_tracks_the_last_effective_change() -> None:
    result = resolve_effective_configuration(
        layer(BASE, inherited=10, frozen=1, locked=["frozen"]),
        [
            layer(GROUPE, inherited=10, introduced=20),
            layer(ENTITE, inherited=8, introduced=15),
            layer(BU, inherited=8, introduced=12, frozen=2, new_item=5),
        ],
        policy(),
    )

    assert result.applied_overrides == {"inherited": ENTITE, "introduced": BU}
    assert result.configuration.origin("inherited") == BU
    assert [(violation.path, violation.source) for violation in result.violations] == [
        ("frozen", BU)
    ]


def test_locked_value_restated_keeps_the_origin_of_the_lock() -> None:
    result = resolve_effective_configuration(
        layer(BASE, security={"audit": True}, locked=["security.audit"]),
        [layer(GROUPE, security={"audit": True})],
        policy(),
    )

    assert result.configuration.origin("security.audit") == BASE


def test_locked_values_report_the_file_that_locks_them() -> None:
    result = resolve_effective_configuration(
        layer(BASE, security={"audit": True, "pii_masking": ["iban"]}, locked=["security.audit"]),
        [layer(GROUPE, locale={"language": "fr"}, locked=["locale"])],
        policy(),
    )

    configuration = result.configuration
    assert configuration.locked_by("security.audit") == BASE
    assert configuration.locked_by("locale.language") == GROUPE
    assert configuration.locked_by("security.pii_masking") is None


# Joker d'un segment dans la politique (types de document, S13)

TYPES = "products.documents.types"


def test_wildcard_strategy_applies_to_every_document_type() -> None:
    rules = policy(**{f"{TYPES}.*.max_auto_amount": "plafond"})
    result = resolve_effective_configuration(
        layer(BASE),
        [
            layer(
                GROUPE, products={"documents": {"types": {"facture": {"max_auto_amount": 5000}}}}
            ),
            layer(BU, products={"documents": {"types": {"facture": {"max_auto_amount": 8000}}}}),
        ],
        rules,
    )

    assert [(v.source, v.path) for v in result.violations] == [
        (BU, f"{TYPES}.facture.max_auto_amount")
    ]


def test_exact_path_wins_over_wildcard() -> None:
    rules = policy(
        **{f"{TYPES}.*.max_auto_amount": "plafond", f"{TYPES}.essai.max_auto_amount": "budget"}
    )

    assert rules.strategy_for(f"{TYPES}.essai.max_auto_amount").value == "budget"
    assert rules.strategy_for(f"{TYPES}.facture.max_auto_amount").value == "plafond"


@pytest.mark.parametrize(
    "path",
    [
        f"{TYPES}.max_auto_amount",
        f"{TYPES}.a.b.max_auto_amount",
        "products.documents.max_auto_amount",
    ],
)
def test_wildcard_matches_exactly_one_segment(path: str) -> None:
    rules = policy(**{f"{TYPES}.*.max_auto_amount": "plafond"})

    assert rules.strategy_for(path).value == "plus_bas_l_emporte"


def test_origin_of_a_section_is_the_lowest_file_that_set_a_value_in_it() -> None:
    result = resolve_effective_configuration(
        layer(BASE, locale={"language": "fr", "currency": "EUR"}),
        [layer(GROUPE, locale={"currency": "CHF"}), layer(ENTITE), layer(BU, llm={"default": "m"})],
        policy(),
    )

    assert result.configuration.origin("locale") == GROUPE
    with pytest.raises(KeyError):
        result.configuration.origin("budgets")
