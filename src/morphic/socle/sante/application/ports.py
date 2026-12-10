"""Ports de la santé."""

from __future__ import annotations

from typing import Protocol


class HealthProbe(Protocol):
    """Sonde d'une dépendance. `check` répond en temps borné et ne lève jamais :
    une dépendance injoignable, lente ou en erreur répond `False`."""

    @property
    def name(self) -> str: ...

    def check(self) -> bool: ...
