"""Vérifications bancaires et comptables, sans dépendance d'entrée-sortie."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from hashlib import sha256
from typing import Any, Literal

from stdnum import iban
from stdnum.eu import vat
from stdnum.exceptions import ValidationError
from stdnum.fr import siren, siret

from intendant.documents.domain.document_type import Control

Status = Literal["conforme", "anomalie", "non_applicable", "indisponible"]
_MONEY = re.compile(r"-?[0-9]{1,14}(?:[.][0-9]{1,2})?")
_ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_CURRENCY = re.compile(r"[A-Z]{3}")
_ROUNDING = Decimal("0.01")
_MAX_AGE = timedelta(days=3_650)
_MAX_DUE = timedelta(days=730)
_MAX_REFERENCE = 160
_MIN_VAT_LENGTH = 4
_MAX_VAT_LENGTH = 16
_CENT = 100


@dataclass(frozen=True, slots=True)
class Check:
    code: Control
    status: Status = "conforme"
    reason: str | None = None
    reference: str | None = None

    def data(self) -> dict[str, str | None]:
        return {
            "code": self.code.value,
            "statut": self.status,
            "motif": self.reason,
            "reference": self.reference,
        }


@dataclass(frozen=True, slots=True)
class SupplierAccount:
    iban: str | None


@dataclass(frozen=True, slots=True)
class DuplicateKey:
    group: str
    cents: int

    def amounts(self) -> tuple[str, str, str]:
        """Montant exact puis voisins à un centime, sous forme d'empreintes."""
        return (
            _digest(self.group, str(self.cents)),
            _digest(self.group, str(self.cents - 1)),
            _digest(self.group, str(self.cents + 1)),
        )


def compact(value: Any) -> str:
    return "".join(value.split()).upper() if isinstance(value, str) else ""


def supplier_identity(fields: Mapping[str, Any]) -> str | None:
    tax = normalized_vat(fields.get("fournisseur_tva"))
    company = siren.compact(compact(fields.get("fournisseur_siren")))
    facility = siret.compact(compact(fields.get("fournisseur_siret")))
    registrations = set()
    if siren.is_valid(company):
        registrations.add(company)
    if siret.is_valid(facility):
        registrations.add(facility[:9])
    if tax.startswith("FR"):
        registrations.add(tax[4:])
    if len(registrations) > 1 or (registrations and tax and not tax.startswith("FR")):
        return None
    if registrations:
        return "FR:" + registrations.pop()
    return tax or None


def duplicate_key(
    org_unit: str, family: str, supplier: str | None, fields: Mapping[str, Any]
) -> DuplicateKey | None:
    number, currency = fields.get("numero"), compact(fields.get("devise"))
    amount = _amount(
        fields.get("total_ht") if family == "bon_de_commande" else fields.get("total_ttc")
    )
    if not supplier or not isinstance(number, str) or len(number) > _MAX_REFERENCE:
        return None
    normalized = re.sub(r"[^A-Z0-9]", "", unicodedata.normalize("NFKC", number).upper())
    if not normalized or amount is None or not _CURRENCY.fullmatch(currency):
        return None
    return DuplicateKey(
        _digest(org_unit, family, supplier, normalized, currency), int(amount * _CENT)
    )


def check_fields(control: Control, fields: Mapping[str, Any], today: date) -> Check:
    if control is Control.VALID_DATE:
        return _date_check(fields, today)
    return _FIELD_CHECKS[control](fields)


def _totals(fields: Mapping[str, Any]) -> Check:
    code = Control.CONSISTENT_TOTALS
    ht, tva, ttc = (_amount(fields.get(name)) for name in ("total_ht", "total_tva", "total_ttc"))
    if fields.get("total_tva") is None and fields.get("total_ttc") is None:
        return Check(code, "non_applicable")
    if ht is None or tva is None or ttc is None:
        return Check(code, "anomalie", "montants_invalides")
    if abs(ht + tva - ttc) > _ROUNDING:
        return Check(code, "anomalie", "ecart_totaux")
    return Check(code)


def _registration(fields: Mapping[str, Any]) -> Check:
    code = Control.SIREN_FORMAT
    company = siren.compact(compact(fields.get("fournisseur_siren")))
    facility = siret.compact(compact(fields.get("fournisseur_siret")))
    if not company and not facility:
        return Check(code, "non_applicable")
    if company and not siren.is_valid(company):
        return Check(code, "anomalie", "siren_invalide")
    if facility and (not siret.is_valid(facility) or (company and facility[:9] != company)):
        return Check(code, "anomalie", "siret_invalide")
    return Check(code)


def _vat_check(fields: Mapping[str, Any]) -> Check:
    code = Control.VAT_NUMBER_FORMAT
    tax = compact(fields.get("fournisseur_tva"))
    if not tax:
        return Check(code, "non_applicable")
    if not normalized_vat(tax):
        return Check(code, "anomalie", "tva_invalide")
    return Check(code)


def _iban_check(fields: Mapping[str, Any]) -> Check:
    code = Control.IBAN_FORMAT
    account = compact(fields.get("fournisseur_iban"))
    if not account:
        return Check(code, "non_applicable")
    return Check(code) if iban.is_valid(account) else Check(code, "anomalie", "iban_invalide")


def _date_check(fields: Mapping[str, Any], today: date) -> Check:
    code = Control.VALID_DATE
    day, due = _day(fields.get("date")), _day(fields.get("echeance"))
    if day is None or not today - _MAX_AGE <= day <= today:
        return Check(code, "anomalie", "date_implausible")
    if fields.get("echeance"):
        if due is None or due - day > _MAX_DUE:
            return Check(code, "anomalie", "echeance_implausible")
        if due < day:
            return Check(code, "anomalie", "echeance_avant_date")
    return Check(code)


def _amount(value: Any) -> Decimal | None:
    return Decimal(value) if isinstance(value, str) and _MONEY.fullmatch(value) else None


def _day(value: Any) -> date | None:
    if not isinstance(value, str) or not _ISO_DATE.fullmatch(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def normalized_vat(value: Any) -> str:
    tax = compact(value)
    if not _MIN_VAT_LENGTH <= len(tax) <= _MAX_VAT_LENGTH:
        return ""
    try:
        normalized = vat.validate(tax)
    except ValidationError:
        return ""
    return "EL" + normalized[2:] if normalized.startswith("GR") else normalized


def _digest(*parts: str) -> str:
    return sha256("\0".join(parts).encode()).hexdigest()


_FIELD_CHECKS = {
    Control.CONSISTENT_TOTALS: _totals,
    Control.SIREN_FORMAT: _registration,
    Control.VAT_NUMBER_FORMAT: _vat_check,
    Control.IBAN_FORMAT: _iban_check,
}
