"""Le compte technique du produit A dans Odoo lit et crée des brouillons de facture, sans
jamais valider une pièce ni écrire dans les achats ou les référentiels (S12, fiche produit A).

Lancé seulement si `MORPHIC_TEST_ODOO_URL`, `MORPHIC_TEST_ODOO_DATABASE` et
`MORPHIC_TEST_ODOO_PRODUIT_A_API_KEY` sont définis (fichier `odoo-produit-a.env` du profil erp).
"""

from __future__ import annotations

import os

import pytest

from morphic.demo.application.inject import ErpInjectionError
from morphic.demo.infrastructure.odoo import OdooClient

URL = os.environ.get("MORPHIC_TEST_ODOO_URL")
DATABASE = os.environ.get("MORPHIC_TEST_ODOO_DATABASE")
KEY = os.environ.get("MORPHIC_TEST_ODOO_PRODUIT_A_API_KEY")

pytestmark = [
    pytest.mark.contract,
    pytest.mark.security,
    pytest.mark.skipif(
        not (URL and DATABASE and KEY), reason="Odoo du profil erp et clé du produit A requis"
    ),
]


@pytest.fixture
def odoo() -> OdooClient:
    return OdooClient(URL or "", DATABASE or "", KEY or "")


def _a_supplier(odoo: OdooClient) -> int:
    [partner] = odoo.search_read("res.partner", [["supplier_rank", ">", 0]], ["id"], limit=1)
    return int(partner["id"])


def test_reads_suppliers_and_purchase_orders(odoo: OdooClient) -> None:
    assert odoo.search_read("res.partner", [["supplier_rank", ">", 0]], ["id"], limit=1)
    assert odoo.search_read("purchase.order", [], ["name"], limit=1)


@pytest.mark.parametrize(
    ("model", "values"),
    [
        ("res.partner", {"name": "Fournisseur ajouté par le produit A"}),
        ("purchase.order", {"partner_id": 1}),
    ],
)
def test_cannot_write_purchases_or_master_data(
    odoo: OdooClient, model: str, values: dict[str, object]
) -> None:
    # Refus des droits d'accès (message dans la langue du compte, fr_FR), pas une erreur de données.
    with pytest.raises(ErpInjectionError, match="pas autorisé"):
        odoo.create(model, [values])


def test_creates_a_draft_supplier_invoice_but_cannot_post_it(odoo: OdooClient) -> None:
    [move_id] = odoo.create(
        "account.move",
        [{"move_type": "in_invoice", "partner_id": _a_supplier(odoo), "ref": "TEST-BROUILLON"}],
    )
    # Le brouillon reste dans Odoo : ce compte n'a pas le droit de supprimer une pièce.
    with pytest.raises(ErpInjectionError, match="validation interdite"):
        odoo.call("account.move", "action_post", ids=[move_id])
    [move] = odoo.search_read("account.move", [["id", "=", move_id]], ["state"])
    assert move["state"] == "draft"
