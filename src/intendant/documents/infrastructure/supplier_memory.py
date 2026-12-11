"""Lecture d'un instantané de corrections approuvées dans le pack de l'UO."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Set
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from intendant.documents.domain.supplier_memory import (
    ApprovedSupplierExample,
    FieldZone,
    SupplierHint,
)

_ORG_UNIT = re.compile(r"[a-z0-9-]+(?:/[a-z0-9-]+)*")
_REFERENCE = re.compile(r"correction-[0-9a-f]{16,64}")
_MAX_BYTES = 128 * 1024
_MAX_EXAMPLES = 3


@dataclass(frozen=True, slots=True)
class PackSupplierMemory:
    root: Path

    def approved_examples(
        self, org_unit: str, vat: str, document_type: str, fields: Set[str]
    ) -> tuple[ApprovedSupplierExample, ...]:
        rows = self._rows(org_unit)
        references = Counter(
            reference for row in rows if isinstance(reference := row.get("reference"), str)
        )
        examples: list[ApprovedSupplierExample] = []
        seen: set[SupplierHint] = set()
        for row in rows:
            example = _example(row, org_unit, vat, document_type, fields)
            if example is None or references[example.reference] != 1 or example.hint in seen:
                continue
            examples.append(example)
            seen.add(example.hint)
            if len(examples) == _MAX_EXAMPLES:
                break
        return tuple(examples)

    def _rows(self, org_unit: str) -> tuple[dict[str, Any], ...]:
        if org_unit and not _ORG_UNIT.fullmatch(org_unit):
            return ()
        try:
            root = self.root.resolve(strict=True)
            path = root / (org_unit or "_groupe") / "exemples.json"
            if path.resolve(strict=True) != path or not path.is_file():
                return ()
            with path.open("rb") as file:
                data = file.read(_MAX_BYTES + 1)
            return _snapshot(data, org_unit)
        except (OSError, ValueError, RuntimeError):
            return ()


def _snapshot(data: bytes, org_unit: str) -> tuple[dict[str, Any], ...]:
    if len(data) > _MAX_BYTES:
        return ()
    payload = json.loads(data, object_pairs_hook=_unique_keys)
    if not isinstance(payload, dict) or payload.get("uo") != org_unit:
        return ()
    rows = payload.get("exemples")
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        return ()
    return tuple(rows)


def _unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("clé de mémoire répétée")
    return value


def _example(
    row: dict[str, Any], org_unit: str, vat: str, document_type: str, fields: Set[str]
) -> ApprovedSupplierExample | None:
    if (
        row.get("uo") != org_unit
        or row.get("statut") != "approuve"
        or row.get("fournisseur_tva") != vat
        or row.get("type") != document_type
    ):
        return None
    reference, field, raw_zone = row.get("reference"), row.get("champ"), row.get("zone")
    if (
        not isinstance(reference, str)
        or not _REFERENCE.fullmatch(reference)
        or not isinstance(field, str)
        or field not in fields
        or not isinstance(raw_zone, str)
    ):
        return None
    try:
        zone = FieldZone(raw_zone)
    except ValueError:
        return None
    return ApprovedSupplierExample(reference, SupplierHint(field, zone))
