"""Adaptateur `FieldsChecker` : JSON Schema (draft 2020-12) des champs d'un type.

Le schéma est écrit par l'intégrateur dans le pack : il est vérifié (méta-schéma, noms de
champs, aucune référence externe, donc aucun accès réseau ou fichier). Les messages d'un
document en défaut nomment le champ et la règle, jamais la valeur (un IBAN, par exemple).
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker, ValidationError
from jsonschema.exceptions import SchemaError
from referencing import Registry
from referencing.exceptions import Unresolvable

FIELD_NAME = re.compile(r"^[a-z][a-z0-9_]*$")
REFERENCES = ("$ref", "$dynamicRef", "$recursiveRef")
# Mots-clés qui changent l'adresse de base ou nomment une cible : ils ouvriraient la voie à
# des références qui ne commencent pas par « # » tout en restant non locales.
FORBIDDEN = ("$id", "$anchor", "$dynamicAnchor", "$recursiveAnchor")
# Registre vide : aucune référence n'est jamais récupérée sur le réseau ou le disque.
_NO_RETRIEVAL: Registry[Any] = Registry()
_TYPES = {
    "string": "texte",
    "number": "nombre",
    "integer": "entier",
    "boolean": "booléen",
    "array": "liste",
    "object": "objet",
}
_REASONS = {
    "pattern": "format incorrect",
    "minLength": "valeur trop courte",
    "maxLength": "valeur trop longue",
    "enum": "valeur non permise",
    "const": "valeur non permise",
    "minimum": "valeur trop petite",
    "maximum": "valeur trop grande",
    "minItems": "trop peu d'éléments",
    "maxItems": "trop d'éléments",
    "additionalProperties": "champ non prévu",
}


class JsonSchemaFieldsChecker:
    def schema_problems(self, schema: Mapping[str, Any]) -> tuple[str, ...]:
        """Complexité : linéaire dans la taille du schéma."""
        problems: list[str] = []
        try:
            Draft202012Validator.check_schema(schema)
        except SchemaError as error:
            where = ".".join(str(part) for part in error.path) or str(error.validator)
            problems.append(f"JSON Schema invalide ({where})")
        problems += sorted(set(_walk_problems(schema)))
        return tuple(problems)

    def document_problems(
        self, schema: Mapping[str, Any], document: Mapping[str, Any]
    ) -> tuple[str, ...]:
        try:
            errors = sorted(
                _validator(schema).iter_errors(document), key=lambda e: list(map(str, e.path))
            )
        except Unresolvable:
            return ("schéma du type : référence introuvable",)
        return tuple(_message(error) for error in errors)

    def verified_document(
        self, schema: Mapping[str, Any], document: Mapping[str, Any]
    ) -> dict[str, Any] | None:
        """Écarte les propriétés en erreur, puis vérifie aussi les contraintes de l'objet."""
        try:
            validator = _validator(schema)
            rejected = {error.path[0] for error in validator.iter_errors(document) if error.path}
            retained = {name: value for name, value in document.items() if name not in rejected}
            return retained if validator.is_valid(retained) else None
        except Unresolvable:
            return None


def _validator(schema: Mapping[str, Any]) -> Draft202012Validator:
    return Draft202012Validator(schema, registry=_NO_RETRIEVAL, format_checker=FormatChecker())


def _walk_problems(node: Any) -> Iterator[str]:
    if isinstance(node, Mapping):
        for keyword in REFERENCES:
            ref = node.get(keyword)
            if isinstance(ref, str) and not ref.startswith("#"):
                yield "référence externe interdite"
        yield from (f"mot-clé interdit : {keyword}" for keyword in FORBIDDEN if keyword in node)
        properties = node.get("properties")
        if isinstance(properties, Mapping):
            yield from (
                f"nom de champ invalide {name!r} (snake_case attendu)"
                for name in properties
                if not FIELD_NAME.fullmatch(str(name))
            )
        for child in node.values():
            yield from _walk_problems(child)
    elif isinstance(node, list):
        for child in node:
            yield from _walk_problems(child)


def _message(error: ValidationError) -> str:
    path = ".".join(str(part) for part in error.path)
    if error.validator == "required":
        instance = error.instance if isinstance(error.instance, Mapping) else {}
        required = error.validator_value if isinstance(error.validator_value, list) else []
        missing = next((str(name) for name in required if name not in instance), "")
        return f"{'.'.join(filter(None, [path, missing]))} : champ obligatoire manquant"
    if error.validator == "type":
        expected = _TYPES.get(str(error.validator_value), str(error.validator_value))
        return f"{path} : {expected} attendu"
    if error.validator == "format":
        return f"{path} : format {error.validator_value} attendu"
    return f"{path} : {_REASONS.get(str(error.validator), 'valeur incorrecte')}"
