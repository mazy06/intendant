"""Adaptateur `PackSchema` : validation des fichiers d'un pack par JSON Schema versionné.

Les schémas sont des fichiers `pack-v<N>.schema.json` ; `pack.yaml` choisit sa version par
`schema_version`. Les messages de `jsonschema` (en anglais, techniques) sont traduits en
messages métier qui nomment le paramètre fautif.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError

from intendant.organisation.domain.configuration import ConfigViolation, PackFile

PACK_SOURCE = "pack.yaml"
_SCHEMA_FILE = re.compile(r"pack-v(\d+)\.schema\.json")
_TYPES = {
    "number": "nombre",
    "integer": "entier",
    "string": "texte",
    "boolean": "booléen",
    "array": "liste",
    "object": "section",
}


class JsonSchemaPackChecker:
    """Valide `pack.yaml` contre le schéma de sa version, et chaque surcharge contre ses
    paramètres (`$defs/parametres`)."""

    def __init__(self, schemas_dir: Path) -> None:
        self._schemas = {
            int(match[1]): json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(schemas_dir.glob("pack-v*.schema.json"))
            if (match := _SCHEMA_FILE.fullmatch(path.name))
        }

    def check(self, files: Sequence[PackFile]) -> tuple[ConfigViolation, ...]:
        """Complexité : linéaire dans la taille des fichiers (validation jsonschema)."""
        pack = next((f for f in files if f.kind == "pack"), None)
        schema, problem = self._schema_for(pack.content if pack else {})
        if schema is None:
            return (ConfigViolation(PACK_SOURCE, "schema_version", problem),)
        validators = {
            "pack": Draft202012Validator(schema),
            "overlay": Draft202012Validator(
                {
                    "$schema": schema["$schema"],
                    "$defs": schema["$defs"],
                    "$ref": "#/$defs/parametres",
                }
            ),
        }
        found = {
            violation
            for file in files
            for error in validators[file.kind].iter_errors(file.content)
            for violation in _violations(file.source, error)
        }
        return tuple(sorted(found, key=lambda v: (v.source, v.path)))

    def _schema_for(self, pack: Mapping[str, object]) -> tuple[dict[str, object] | None, str]:
        supported = ", ".join(str(v) for v in sorted(self._schemas))
        if "schema_version" not in pack:
            return None, f"version de schéma absente, versions supportées : {supported}"
        version = pack["schema_version"]
        if isinstance(version, int) and not isinstance(version, bool) and version in self._schemas:
            return self._schemas[version], ""
        return None, f"version de schéma {version!r} inconnue, versions supportées : {supported}"


def _violations(source: str, error: ValidationError) -> Iterator[ConfigViolation]:
    """Une ou plusieurs violations métier pour une erreur jsonschema."""
    parent = ".".join(str(part) for part in error.absolute_path)
    prefix = f"{parent}." if parent else ""
    instance = error.instance if isinstance(error.instance, Mapping) else {}
    if error.validator == "additionalProperties":
        schema = error.schema if isinstance(error.schema, Mapping) else {}
        allowed = set(schema.get("properties", {}))
        for key in sorted(set(instance) - allowed):
            yield ConfigViolation(source, f"{prefix}{key}", "paramètre inconnu")
    elif error.validator == "required":
        for key in _as_list(error.validator_value):
            if key not in instance:
                yield ConfigViolation(source, f"{prefix}{key}", "paramètre obligatoire")
    elif error.validator == "oneOf" and (inner := _value_error(error)) is not None:
        # Liste ou {$replace: [...]} bien formée, mais un élément hors des valeurs permises.
        yield ConfigViolation(source, parent, _reason(str(inner.validator), inner.validator_value))
    else:
        yield ConfigViolation(source, parent, _reason(str(error.validator), error.validator_value))


def _value_error(error: ValidationError) -> ValidationError | None:
    """Erreur sur la valeur d'un élément dans une branche de `oneOf` dont la forme convient."""
    return next((e for e in error.context or () if e.validator == "enum"), None)


_FIXED_REASONS = {
    "oneOf": "liste attendue, ou {$replace: [...]}",
    "pattern": "format invalide",
    "minLength": "texte vide",
    "uniqueItems": "liste avec doublons",
}


def _reason(rule: str, expected: object) -> str:
    """Message métier d'une règle du schéma ; `expected` est la valeur de la règle."""
    if rule == "type":
        return f"type invalide : {_TYPES.get(str(expected), str(expected))} attendu"
    if rule in {"minimum", "maximum"}:
        return f"{'au moins' if rule == 'minimum' else 'au plus'} {expected}"
    if rule == "enum":
        allowed = ", ".join(sorted(str(value) for value in _as_list(expected)))
        return f"valeur non autorisée, attendu : {allowed}"
    return _FIXED_REASONS.get(rule, f"règle « {rule} » non respectée")


def _as_list(value: object) -> list[object]:
    return list(value) if isinstance(value, list | tuple) else []
