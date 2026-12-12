"""Liens navigateur dérivés des références ERP et de l'adresse web effective de l'UO."""

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from intendant.organisation.public import (
    OrganisationError,
    OrgUnitPath,
    ResolveEffectiveConfiguration,
)

_ODOO_ID = re.compile(r"[1-9][0-9]{0,18}")
_ERP_NEXT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,139}")
_ROUTES = {
    "odoo": (_ODOO_ID, "/odoo/account.move/"),
    "erpnext": (_ERP_NEXT_ID, "/desk/purchase-invoice/"),
}
_UNSAFE_URL = re.compile(r"[\s\x00-\x1f\x7f\\?#]")


@dataclass(frozen=True, slots=True)
class DraftLinks:
    config: ResolveEffectiveConfiguration

    def __call__(self, unit: str, destination: str, reference: str) -> str | None:
        route = _ROUTES.get(destination)
        if route is None or not route[0].fullmatch(reference):
            return None
        try:
            resolution = self.config.execute(OrgUnitPath(unit))
        except OrganisationError:
            return None
        values = resolution.configuration.values
        base = values.get("connectors.erp.web_url")
        if (
            resolution.violations
            or destination != values.get("connectors.erp.type")
            or not isinstance(base, str)
            or not _is_web_root(base)
        ):
            return None
        return f"{base.rstrip('/')}{route[1]}{reference}"


def _is_web_root(base: str) -> bool:
    if _UNSAFE_URL.search(base):
        return False
    try:
        parts = urlsplit(base)
        return bool(
            parts.scheme in ("http", "https")
            and parts.hostname
            and "@" not in parts.netloc
            and (parts.port is None or parts.port > 0)
        )
    except ValueError:
        return False
