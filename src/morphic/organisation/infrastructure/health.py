"""Adaptateur du port `HealthProbe` de la santé : le pack se lit et se résout pour le groupe."""

from __future__ import annotations

from morphic.organisation.application.configuration import ResolveEffectiveConfiguration
from morphic.organisation.application.errors import OrganisationError
from morphic.organisation.domain.org_unit import OrgUnitPath


class PackHealthProbe:
    name = "pack"

    def __init__(self, resolve: ResolveEffectiveConfiguration) -> None:
        self._resolve = resolve

    def check(self) -> bool:
        try:
            self._resolve.execute(OrgUnitPath(""))
        except OrganisationError:
            return False
        return True
