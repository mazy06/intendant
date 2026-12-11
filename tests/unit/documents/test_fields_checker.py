"""Adaptateur JSON Schema des champs d'un type de document."""

from __future__ import annotations

from typing import Any

import pytest

from intendant.documents.infrastructure.fields_schema import JsonSchemaFieldsChecker

pytestmark = pytest.mark.unit

checker = JsonSchemaFieldsChecker()
SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["numero", "date", "total_ttc"],
    "properties": {
        "numero": {"type": "string", "minLength": 1},
        "date": {"type": "string", "format": "date"},
        "total_ttc": {"type": "string", "pattern": "^-?[0-9]+([.][0-9]{1,2})?$"},
        "devise": {"enum": ["EUR", "CHF"]},
        "lignes": {
            "type": "array",
            "items": {"type": "object", "properties": {"quantite": {"type": "string"}}},
        },
    },
}
VALID = {"numero": "F-1", "date": "2026-03-01", "total_ttc": "120.00"}


def test_a_valid_schema_has_no_problem() -> None:
    assert checker.schema_problems(SCHEMA) == ()


@pytest.mark.parametrize(
    ("schema", "problem"),
    [
        ({"type": "objet"}, "JSON Schema invalide (type)"),
        ({"properties": {"Numéro": {}}}, "nom de champ invalide 'Numéro' (snake_case attendu)"),
        ({"$ref": "https://exemple.test/schema.json"}, "référence externe interdite"),
        (
            {"properties": {"a": {"$ref": "file:///etc/passwd"}}},
            "référence externe interdite",
        ),
        (
            {"properties": {"a": {"$dynamicRef": "https://exemple.test/s.json"}}},
            "référence externe interdite",
        ),
        ({"$id": "https://exemple.test/", "properties": {}}, "mot-clé interdit : $id"),
        ({"$defs": {"m": {"$anchor": "m"}}}, "mot-clé interdit : $anchor"),
        ({"$defs": {"m": {"$dynamicAnchor": "m"}}}, "mot-clé interdit : $dynamicAnchor"),
    ],
)
def test_schema_problems(schema: dict[str, Any], problem: str) -> None:
    assert problem in checker.schema_problems(schema)


def test_a_local_reference_is_allowed() -> None:
    schema = {"$defs": {"m": {"type": "string"}}, "properties": {"a": {"$ref": "#/$defs/m"}}}

    assert checker.schema_problems(schema) == ()


def test_a_conforming_document_has_no_problem() -> None:
    assert checker.document_problems(SCHEMA, VALID) == ()


@pytest.mark.parametrize(
    ("document", "problem"),
    [
        ({"numero": "F-1", "date": "2026-03-01"}, "total_ttc : champ obligatoire manquant"),
        (VALID | {"total_ttc": "cent euros"}, "total_ttc : format incorrect"),
        (VALID | {"date": "01/03/2026"}, "date : format date attendu"),
        (VALID | {"numero": ""}, "numero : valeur trop courte"),
        (VALID | {"numero": 12}, "numero : texte attendu"),
        (VALID | {"devise": "USD"}, "devise : valeur non permise"),
        (VALID | {"lignes": [{"quantite": 3}]}, "lignes.0.quantite : texte attendu"),
    ],
)
def test_document_problems_name_the_field(document: dict[str, Any], problem: str) -> None:
    assert checker.document_problems(SCHEMA, document) == (problem,)


def test_a_problem_never_repeats_the_value() -> None:
    problems = checker.document_problems(
        SCHEMA, VALID | {"total_ttc": "FR7630006000011234567890189"}
    )

    assert "FR76" not in " ".join(problems)


def test_no_reference_is_ever_retrieved(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("tentative d'accès réseau ou fichier")

    monkeypatch.setattr("urllib.request.urlopen", refuse)
    schema = {"properties": {"a": {"$dynamicRef": "https://exemple.test/s.json"}}}

    assert checker.document_problems(schema, {"a": 1}) == (
        "schéma du type : référence introuvable",
    )


def test_a_broken_local_reference_does_not_crash() -> None:
    schema = {"properties": {"a": {"$ref": "#/$defs/absent"}}}

    assert checker.document_problems(schema, {"a": 1}) == (
        "schéma du type : référence introuvable",
    )
