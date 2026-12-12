from pathlib import Path

import pytest

from intendant.bootstrap.services import build_pack_services
from intendant.documents.infrastructure.draft_links import DraftLinks

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("unit", "destination", "reference", "expected"),
    [
        ("exemple-france/bu-services", "odoo", "1", "http://localhost:8069/odoo/account.move/1"),
        (
            "exemple-deutschland/bu-equipements",
            "erpnext",
            "ACC-PINV-2026-00001",
            "http://localhost:8090/desk/purchase-invoice/ACC-PINV-2026-00001",
        ),
        ("exemple-france/bu-services", "erpnext", "ACC-PINV-2026-00001", None),
        ("exemple-france/bu-services", "odoo", "../123", None),
        ("exemple-deutschland/bu-equipements", "erpnext", "../", None),
        ("inconnue", "odoo", "1", None),
    ],
)
def test_le_lien_utilise_l_adresse_web_de_l_uo(
    unit: str, destination: str, reference: str, expected: str | None
) -> None:
    pack = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"
    links = DraftLinks(build_pack_services(pack).resolve)
    assert links(unit, destination, reference) == expected
