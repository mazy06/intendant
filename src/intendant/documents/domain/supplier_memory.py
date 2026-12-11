"""Repères issus des corrections approuvées, indépendants des valeurs historiques."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

_VAT = re.compile(r"(?:FR[0-9A-Z]{2}[0-9]{9}|DE[0-9]{9})")


class FieldZone(StrEnum):
    HEADER = "entete"
    SUPPLIER = "bloc_fournisseur"
    LINES = "lignes"
    TOTALS = "totaux"
    PAYMENT = "bloc_paiement"


@dataclass(frozen=True, slots=True)
class SupplierHint:
    field: str
    zone: FieldZone


@dataclass(frozen=True, slots=True)
class ApprovedSupplierExample:
    reference: str
    hint: SupplierHint


def supplier_vat(value: str) -> str | None:
    """Identifiant de TVA normalisé pour les fournisseurs FR et DE de la démo."""
    normalized = "".join(value.split()).upper()
    return normalized if _VAT.fullmatch(normalized) else None
