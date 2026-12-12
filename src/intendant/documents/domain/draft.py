"""Données autorisées pour un brouillon fournisseur, sans instruction de paiement."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from hashlib import sha256
from typing import Any

_MAX_REFERENCE = 160
_AMOUNT = re.compile(r"[0-9]{1,14}(?:\.[0-9]{1,2})?")
_VAT = re.compile(r"[A-Z]{2}[A-Z0-9]{4,16}")


class DraftError(Exception):
    """Un motif stable sans données du document ni message d'un service externe."""


@dataclass(frozen=True, slots=True)
class SupplierDraft:
    key: str
    number: str
    vat: str
    day: str
    due: str | None
    net: Decimal
    tax: Decimal
    gross: Decimal


def supplier_draft(unit: str, fingerprint: str, fields: Mapping[str, Any]) -> SupplierDraft:
    number = fields.get("numero")
    vat = fields.get("fournisseur_tva")
    if not isinstance(number, str) or not number.strip() or len(number) > _MAX_REFERENCE:
        raise DraftError("reference_invalide")
    if not isinstance(vat, str) or not _VAT.fullmatch(vat.replace(" ", "").upper()):
        raise DraftError("fournisseur_non_identifie")
    if fields.get("devise") != "EUR":
        raise DraftError("devise_non_geree")
    net, tax, gross = (_amount(fields.get(name)) for name in ("total_ht", "total_tva", "total_ttc"))
    if gross != net + tax or not net:
        raise DraftError("totaux_incoherents")
    key = sha256(f"{unit}:{fingerprint}".encode()).hexdigest()
    due = fields.get("echeance")
    return SupplierDraft(
        key,
        number,
        vat.replace(" ", "").upper(),
        _date(fields.get("date")),
        _date(due) if due else None,
        net,
        tax,
        gross,
    )


def _amount(value: Any) -> Decimal:
    if not isinstance(value, str) or not _AMOUNT.fullmatch(value):
        raise DraftError("montant_invalide")
    return Decimal(value)


def _date(value: Any) -> str:
    if not isinstance(value, str):
        raise DraftError("date_invalide")
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise DraftError("date_invalide") from None
