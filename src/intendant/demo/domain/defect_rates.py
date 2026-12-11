"""Proportions des défauts volontaires, en pour cent des documents reçus.

Valeurs par défaut du catalogue (cadrage 12, section 3), surchargeables défaut par défaut.
Un document porte au plus un défaut : la somme des proportions ne dépasse pas 100.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from intendant.demo.domain.documents import DefectKind

_MAX_PERCENT = 100


class InvalidDefectRatesError(ValueError):
    pass


@dataclass(frozen=True)
class DefectRates:
    percents: tuple[tuple[DefectKind, int], ...]
    """Un couple par défaut du catalogue, dans l'ordre de `DefectKind`."""

    @classmethod
    def of(cls, percents: Mapping[DefectKind, object]) -> DefectRates:
        """Proportions données, 0 pour les défauts absents ; lève `InvalidDefectRatesError`."""
        checked = tuple((kind, _percent(kind, percents.get(kind, 0))) for kind in DefectKind)
        if sum(value for _, value in checked) > _MAX_PERCENT:
            raise InvalidDefectRatesError(
                "la somme des proportions dépasse 100 % : un document porte au plus un défaut"
            )
        return cls(checked)

    def merged(self, overrides: Mapping[str, object]) -> DefectRates:
        """Surcharge par nom de défaut (`{"scan": 20}`) ; les autres gardent leur valeur."""
        names = {kind.value: kind for kind in DefectKind}
        unknown = sorted(set(overrides) - set(names))
        if unknown:
            raise InvalidDefectRatesError(
                f"défaut inconnu : {', '.join(unknown)} ; défauts : {', '.join(names)}"
            )
        values: dict[DefectKind, object] = dict(self.percents)
        values.update({names[name]: value for name, value in overrides.items()})
        return DefectRates.of(values)

    def percent(self, kind: DefectKind) -> int:
        return dict(self.percents)[kind]

    def count(self, kind: DefectKind, total: int) -> int:
        """Nombre de documents touchés parmi `total`, arrondi au plus proche (0,5 → 1)."""
        return (total * self.percent(kind) * 2 + _MAX_PERCENT) // (2 * _MAX_PERCENT)

    def as_dict(self) -> dict[str, int]:
        return {kind.value: value for kind, value in self.percents}


def _percent(kind: DefectKind, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidDefectRatesError(f"« {kind.value} » : entier attendu, reçu {value!r}")
    if not 0 <= value <= _MAX_PERCENT:
        raise InvalidDefectRatesError(f"« {kind.value} » : {value} hors de 0 à 100")
    return value


CATALOG = DefectRates.of(
    {
        DefectKind.SCAN: 15,
        DefectKind.BUNDLE: 5,
        DefectKind.DUPLICATE: 3,
        DefectKind.WRONG_TOTAL: 3,
        DefectKind.IBAN_CHANGE: 1,
        DefectKind.HIDDEN_INSTRUCTION: 2,
        DefectKind.UNKNOWN_SUPPLIER: 4,
        DefectKind.MIXED_LANGUAGES: 5,
    }
)
NO_DEFECTS = DefectRates.of({})
