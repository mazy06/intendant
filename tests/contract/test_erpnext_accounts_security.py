"""Le compte technique du produit A dans ERPNext lit et crée des brouillons de facture d'achat,
sans jamais en valider une ni écrire dans les achats ou les référentiels (S12, fiche produit A).

Lancé seulement si `INTENDANT_TEST_ERPNEXT_URL`, `INTENDANT_TEST_ERPNEXT_PRODUIT_A_API_KEY` et
`INTENDANT_TEST_ERPNEXT_PRODUIT_A_API_SECRET` sont définis (fichier `erpnext-produit-a.env`).
"""

from __future__ import annotations

import os
from typing import Any

import pytest

from intendant.demo.application.inject import ErpInjectionError
from intendant.demo.infrastructure.erpnext import COMPANY, ErpNextClient

URL = os.environ.get("INTENDANT_TEST_ERPNEXT_URL")
KEY = os.environ.get("INTENDANT_TEST_ERPNEXT_PRODUIT_A_API_KEY")
SECRET = os.environ.get("INTENDANT_TEST_ERPNEXT_PRODUIT_A_API_SECRET")

pytestmark = [
    pytest.mark.contract,
    pytest.mark.security,
    pytest.mark.skipif(
        not (URL and KEY and SECRET), reason="ERPNext du profil erp et clé du produit A requis"
    ),
]


@pytest.fixture
def erpnext() -> ErpNextClient:
    return ErpNextClient(URL or "", KEY or "", SECRET or "")


def _received_order(erpnext: ErpNextClient) -> dict[str, Any]:
    [order] = erpnext.find("Purchase Order", [["status", "=", "To Bill"]], ["name"])[:1]
    return erpnext.get("Purchase Order", order["name"])


def _draft_invoice(order: dict[str, Any], docstatus: int = 0) -> dict[str, Any]:
    return {
        "doctype": "Purchase Invoice",
        "supplier": order["supplier"],
        "company": COMPANY,
        "bill_no": "TEST-BROUILLON",
        "items": [
            {
                "item_code": i["item_code"],
                "qty": i["qty"],
                "rate": i["rate"],
                "purchase_order": order["name"],
            }
            for i in order["items"][:1]
        ],
        "docstatus": docstatus,
    }


def test_reads_suppliers_and_purchase_orders(erpnext: ErpNextClient) -> None:
    assert erpnext.find("Supplier", [], ["name"])
    assert _received_order(erpnext)["items"]


@pytest.mark.parametrize(
    "doc",
    [
        {"doctype": "Supplier", "supplier_name": "Ajouté par le produit A"},
        {"doctype": "Item", "item_code": "AJOUT-PRODUIT-A", "item_group": "Products"},
    ],
)
def test_cannot_write_master_data(erpnext: ErpNextClient, doc: dict[str, Any]) -> None:
    with pytest.raises(ErpInjectionError, match="role permission"):
        erpnext.insert(doc)


def test_cannot_create_a_purchase_order(erpnext: ErpNextClient) -> None:
    order = _received_order(erpnext)
    with pytest.raises(ErpInjectionError, match="role permission"):
        erpnext.insert({k: order[k] for k in ("doctype", "supplier", "company", "items")})


def test_creates_a_draft_purchase_invoice_but_cannot_submit_one(erpnext: ErpNextClient) -> None:
    order = _received_order(erpnext)

    draft = erpnext.insert(_draft_invoice(order))

    # Le brouillon reste dans ERPNext : ce compte n'a pas le droit de supprimer une pièce.
    assert draft["docstatus"] == 0
    with pytest.raises(ErpInjectionError, match="role permission"):
        erpnext.insert(_draft_invoice(order, docstatus=1))


def test_cannot_submit_its_draft_by_updating_it(erpnext: ErpNextClient) -> None:
    draft = erpnext.insert(_draft_invoice(_received_order(erpnext)))

    with pytest.raises(ErpInjectionError, match="refusé"):
        erpnext.update("Purchase Invoice", draft["name"], {"docstatus": 1})
    assert erpnext.get("Purchase Invoice", draft["name"])["docstatus"] == 0
