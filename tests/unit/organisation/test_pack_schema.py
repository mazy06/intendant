"""Schéma JSON du pack : cohérence avec le produit et messages d'erreur (adaptateur)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from intendant.organisation.domain.configuration import PackFile
from intendant.organisation.infrastructure.json_schema import JsonSchemaPackChecker

pytestmark = pytest.mark.unit

DATA = (
    Path(__file__).resolve().parents[3]
    / "src"
    / "intendant"
    / "organisation"
    / "infrastructure"
    / "data"
)
SCHEMA = json.loads((DATA / "schemas" / "pack-v1.schema.json").read_text(encoding="utf-8"))
checker = JsonSchemaPackChecker(DATA / "schemas")


def _resolved(node: dict[str, object]) -> dict[str, object]:
    ref = node.get("$ref")
    return SCHEMA["$defs"][str(ref).rsplit("/", 1)[-1]] if ref else node  # type: ignore[no-any-return]


def _leaves(node: dict[str, object], prefix: str = "") -> dict[str, dict[str, object]]:
    """Paramètres feuilles du schéma : chemin → définition ; `*` pour une clé libre (un type
    de document)."""
    found: dict[str, dict[str, object]] = {}
    for key, child in node.get("properties", {}).items():  # type: ignore[attr-defined]
        path = f"{prefix}{key}"
        entries = child.get("additionalProperties")
        if child.get("type") == "object" and "properties" in child:
            found |= _leaves(child, f"{path}.")
        elif isinstance(entries, dict):
            found |= _leaves(_resolved(entries), f"{path}.*.")
        else:
            found[path] = child
    return found


PARAMETERS = _leaves(SCHEMA["$defs"]["parametres"])
TYPES = "products.documents.types."


def _flat(document: dict[str, object], prefix: str = "") -> dict[str, object]:
    flat: dict[str, object] = {}
    for key, value in document.items():
        if isinstance(value, dict):
            flat |= _flat(value, f"{prefix}{key}.")
        else:
            flat[f"{prefix}{key}"] = value
    return flat


def _pack(**defaults: object) -> PackFile:
    return PackFile("pack.yaml", "pack", {"schema_version": 1, "defaults": defaults})


def _overlay(**values: object) -> PackFile:
    return PackFile("overlays/fr.yaml", "overlay", values)


def _found(*files: PackFile) -> list[tuple[str, str, str]]:
    return [(v.source, v.path, v.reason) for v in checker.check(list(files))]


# Cohérence du schéma avec le produit


def test_every_parameter_is_documented() -> None:
    undocumented = [path for path, spec in PARAMETERS.items() if not spec.get("description")]

    assert undocumented == []


def test_schema_defaults_match_product_defaults() -> None:
    defaults = yaml.safe_load((DATA / "defaults.yaml").read_text(encoding="utf-8"))
    # Les types de document livrés sont du contenu du produit, pas des valeurs par défaut
    # d'un paramètre : leur validité est vérifiée par test_product_defaults_are_valid.
    product = {
        k: v for k, v in _flat(defaults).items() if k != "locked" and not k.startswith(TYPES)
    }

    assert {path: PARAMETERS[path].get("default") for path in product} == product


def test_schema_merge_rules_match_merge_policy() -> None:
    policy = yaml.safe_load((DATA / "merge_policy.yaml").read_text(encoding="utf-8"))["strategies"]
    declared = {
        p: s["x-intendant-fusion"] for p, s in PARAMETERS.items() if "x-intendant-fusion" in s
    }

    assert declared == policy


def test_product_defaults_are_valid() -> None:
    defaults = yaml.safe_load((DATA / "defaults.yaml").read_text(encoding="utf-8"))

    assert (
        _found(
            PackFile("pack.yaml", "pack", {"schema_version": 1, "defaults": {}}),
            PackFile("produit/defaults.yaml", "overlay", defaults),
        )
        == []
    )


# Messages d'erreur


def test_valid_files_have_no_violation() -> None:
    files = [
        _pack(
            locale={"language": "fr"}, security={"pii_masking": ["iban"]}, locked=["security.audit"]
        ),
        _overlay(
            connectors={"erp": {"type": "odoo", "endpoint": "env://ODOO_FR_URL"}},
            products={"documents": {"einvoice_formats": {"$replace": ["facturx"]}}},
        ),
    ]

    assert _found(*files) == []


def test_wrong_type_names_file_path_and_expected_type() -> None:
    found = _found(_pack(), _overlay(products={"documents": {"max_auto_amount": "beaucoup"}}))

    assert found == [
        ("overlays/fr.yaml", "products.documents.max_auto_amount", "type invalide : nombre attendu")
    ]


def test_boolean_is_not_accepted_as_a_number() -> None:
    found = _found(_pack(budgets={"llm_monthly_eur": True}))

    assert found == [
        ("pack.yaml", "defaults.budgets.llm_monthly_eur", "type invalide : nombre attendu")
    ]


def test_bounds_are_reported() -> None:
    found = _found(_pack(), _overlay(products={"documents": {"auto_validate_threshold": 1.5}}))

    assert found == [
        ("overlays/fr.yaml", "products.documents.auto_validate_threshold", "au plus 1")
    ]


def test_unknown_parameter_is_reported_with_its_own_path() -> None:
    found = _found(_pack(), _overlay(products={"documents": {"max_auto_amout": 100}}))

    assert found == [("overlays/fr.yaml", "products.documents.max_auto_amout", "paramètre inconnu")]


def test_unknown_value_lists_allowed_values() -> None:
    found = _found(_pack(), _overlay(connectors={"erp": {"type": "sap", "endpoint": "x"}}))

    assert found == [
        ("overlays/fr.yaml", "connectors.erp.type", "valeur non autorisée, attendu : erpnext, odoo")
    ]


@pytest.mark.parametrize(
    "controls", [["doublon", "verifier_tout"], {"$replace": ["verifier_tout"]}]
)
def test_unknown_item_of_a_list_lists_allowed_values(controls: object) -> None:
    types = {"types": {"facture": {"controls": controls}}}

    [(source, path, reason)] = _found(_pack(), _overlay(products={"documents": types}))

    assert (source, path) == ("overlays/fr.yaml", "products.documents.types.facture.controls")
    assert reason.startswith("valeur non autorisée, attendu : date_valide, doublon")


def test_list_replacement_with_an_extra_key_is_rejected() -> None:
    found = _found(_pack(), _overlay(security={"pii_masking": {"$replace": ["iban"], "x": 1}}))

    assert found == [
        ("overlays/fr.yaml", "security.pii_masking", "liste attendue, ou {$replace: [...]}")
    ]


def test_missing_schema_version_is_reported_with_supported_versions() -> None:
    found = _found(PackFile("pack.yaml", "pack", {"defaults": {}}))

    assert found == [
        ("pack.yaml", "schema_version", "version de schéma absente, versions supportées : 1")
    ]


@pytest.mark.parametrize("version", [2, "1", True])
def test_unknown_schema_version_is_reported(version: object) -> None:
    found = _found(
        PackFile("pack.yaml", "pack", {"schema_version": version, "defaults": {}}), _overlay(x=1)
    )

    assert found == [
        (
            "pack.yaml",
            "schema_version",
            f"version de schéma {version!r} inconnue, versions supportées : 1",
        )
    ]


def test_violations_are_sorted_by_file_then_path() -> None:
    found = _found(_pack(budgets={"llm_monthly_eur": -1}), _overlay(zz=1, aa=1))

    assert [(s, p) for s, p, _ in found] == [
        ("overlays/fr.yaml", "aa"),
        ("overlays/fr.yaml", "zz"),
        ("pack.yaml", "defaults.budgets.llm_monthly_eur"),
    ]


def test_missing_required_parameter_is_reported_with_its_path() -> None:
    found = _found(_pack(), _overlay(connectors={"erp": {"type": "odoo"}}))

    assert found == [("overlays/fr.yaml", "connectors.erp.endpoint", "paramètre obligatoire")]


def test_required_fields_of_a_type_are_a_growing_set() -> None:
    assert PARAMETERS[f"{TYPES}*.fields.required"]["x-intendant-fusion"] == "ensemble_croissant"
