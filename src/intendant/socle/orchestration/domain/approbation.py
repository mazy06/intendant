"""Exemple de traitement : approbation d'une dépense, humaine au-dessus du plafond de l'UO."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from intendant.socle.orchestration.domain.run import InvalidRunRequestError

_REFERENCE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_MAX_AMOUNT = Decimal("1e12")


@dataclass(frozen=True, slots=True)
class ExpenseRequest:
    reference: str
    amount: Decimal

    @classmethod
    def parse(cls, inputs: Mapping[str, str]) -> ExpenseRequest:
        reference, raw = _required(inputs, "reference"), _required(inputs, "montant")
        if not _REFERENCE.fullmatch(reference):
            raise InvalidRunRequestError("reference : identifiant attendu")
        try:
            amount = Decimal(raw)
        except InvalidOperation:
            raise InvalidRunRequestError("montant : nombre attendu") from None
        if not amount.is_finite() or not Decimal(0) < amount < _MAX_AMOUNT:
            raise InvalidRunRequestError("montant : nombre positif attendu")
        return cls(reference, amount)


def needs_human_approval(amount: Decimal, ceiling: Decimal) -> bool:
    """Au-delà du plafond d'approbation automatique de l'UO, un humain décide."""
    return amount > ceiling


def _required(inputs: Mapping[str, str], name: str) -> str:
    try:
        return inputs[name]
    except KeyError:
        raise InvalidRunRequestError(f"{name} : valeur manquante") from None
