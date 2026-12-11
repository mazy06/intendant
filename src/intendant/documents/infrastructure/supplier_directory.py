"""Référentiel fournisseur du pack, en lecture seule et cloisonné par UO."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from intendant.documents.domain.controls import SupplierAccount, compact, supplier_identity

_UNIT = re.compile(r"[a-z0-9-]+(?:/[a-z0-9-]+)*")
_MAX_BYTES = 512 * 1024


@dataclass(frozen=True, slots=True)
class PackSupplierDirectory:
    root: Path

    def bank_identity(self, org_unit: str, supplier: str) -> SupplierAccount | None:
        if org_unit and not _UNIT.fullmatch(org_unit):
            return None
        try:
            root = self.root.resolve(strict=True)
            path = root / (org_unit or "_groupe") / "fournisseurs.json"
            if path.resolve(strict=True) != path or not path.is_file():
                return None
            with path.open("rb") as file:
                data = file.read(_MAX_BYTES + 1)
            return _bank_identity(data, org_unit, supplier)
        except (OSError, ValueError, RuntimeError):
            return None


def _bank_identity(data: bytes, org_unit: str, supplier: str) -> SupplierAccount | None:
    if len(data) > _MAX_BYTES:
        return None
    snapshot = json.loads(data)
    if not isinstance(snapshot, dict) or snapshot.get("uo") != org_unit:
        return None
    rows = snapshot.get("fournisseurs")
    if not isinstance(rows, list):
        return None
    matches = [
        row
        for row in rows
        if isinstance(row, dict)
        and supplier_identity(
            {
                "fournisseur_tva": row.get("tva"),
                "fournisseur_siren": row.get("siren"),
                "fournisseur_siret": row.get("siret"),
            }
        )
        == supplier
    ]
    return SupplierAccount(compact(matches[0].get("iban")) or None) if len(matches) == 1 else None
