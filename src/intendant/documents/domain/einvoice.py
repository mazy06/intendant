"""Facture électronique lue sans LLM : format, type canonique, champs, cohérence PDF / XML.

Les champs portent les noms du modèle canonique (`shared_kernel.documents`) et gardent le
texte du XML (montants à point, dates ISO 8601) : la donnée structurée fait foi.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Any

from intendant.shared_kernel.documents import CANONICAL_MODELS

# Code du type de document (BT-3, UNTDID 1001) vers le modèle canonique.
_TYPE_CODES = {"380": "facture", "384": "facture", "389": "facture", "381": "avoir", "261": "avoir"}
# Champs comparés au texte du PDF visible d'une Factur-X.
COMPARED_FIELDS = ("numero", "date", "total_ttc")
_SPACES = re.compile(r"[\s\u00a0\u202f]+")


class EInvoiceFormat(StrEnum):
    FACTUR_X = "factur-x"
    CII = "cii"
    UBL = "ubl"
    XRECHNUNG = "xrechnung"

    @property
    def code(self) -> str:
        """Pour l'audit, qui n'accepte pas le tiret."""
        return self.value.replace("-", "_")


class UnsafeXmlError(ValueError):
    """XML refusé avant toute lecture : DTD, entités, ou taille hors borne."""


@dataclass(frozen=True, slots=True)
class ElectronicInvoice:
    format: EInvoiceFormat
    canonical: str | None  # `facture`, `avoir`, ou `None` si le code de type est inconnu
    fields: Mapping[str, Any] = field(repr=False)
    supplier_vat: str | None = field(default=None, repr=False)


def canonical_type(type_code: str) -> str | None:
    return _TYPE_CODES.get(type_code.strip())


def missing_fields(invoice: ElectronicInvoice) -> tuple[str, ...]:
    """Champs obligatoires du modèle canonique absents du XML, triés."""
    if invoice.canonical is None:
        return ("type",)
    required = CANONICAL_MODELS[invoice.canonical].required
    return tuple(sorted(name for name in required if not invoice.fields.get(name)))


def incoherences(fields: Mapping[str, Any], pdf_text: str) -> tuple[str, ...]:
    """Champs comparés dont la valeur du XML n'apparaît pas dans le texte du PDF, sous
    l'une de ses formes d'affichage (française, allemande, ISO). Espaces normalisés."""
    text = _SPACES.sub(" ", pdf_text)
    return tuple(
        name
        for name in COMPARED_FIELDS
        if fields.get(name)
        and not any(_appears(form, text) for form in visual_forms(name, str(fields[name])))
    )


def visual_forms(name: str, value: str) -> set[str]:
    if not value:
        return set()
    if name in {"date", "echeance"}:
        return _date_forms(value)
    if name in {"total_ht", "total_tva", "total_ttc"}:
        return _amount_forms(value)
    return {_SPACES.sub(" ", value)}


def _date_forms(value: str) -> set[str]:
    try:
        day = date.fromisoformat(value)
    except ValueError:
        return {value}
    return {value, day.strftime("%d/%m/%Y"), day.strftime("%d.%m.%Y")}


def _amount_forms(value: str) -> set[str]:
    units, _, cents = value.partition(".")
    grouped = f"{int(units):,}" if units.lstrip("-").isdigit() else units
    forms = {value}
    for thousands, decimal in ((" ", ","), ("", ","), (".", ","), (",", "."), ("", ".")):
        forms.add(grouped.replace(",", thousands) + (decimal + cents if cents else ""))
    return forms


def _appears(form: str, text: str) -> bool:
    """Présent, et pas au milieu d'un nombre ou d'un mot plus long."""
    pattern = rf"(?<![0-9A-Za-z]){re.escape(form)}(?![0-9A-Za-z])"
    return re.search(pattern, text) is not None
