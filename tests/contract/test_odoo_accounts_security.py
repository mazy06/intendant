"""Le compte technique du produit A dans Odoo lit et crée des brouillons de facture, sans
jamais valider une pièce ni écrire dans les achats ou les référentiels (S12, fiche produit A).

Lancé seulement si `INTENDANT_TEST_ODOO_URL`, `INTENDANT_TEST_ODOO_DATABASE` et
`INTENDANT_TEST_ODOO_PRODUIT_A_API_KEY` sont définis (fichier `odoo-produit-a.env` du profil erp).
"""

from __future__ import annotations

import os

import pytest

from intendant.demo.application.inject import ErpInjectionError
from intendant.demo.infrastructure.odoo import OdooClient

URL = os.environ.get("INTENDANT_TEST_ODOO_URL")
DATABASE = os.environ.get("INTENDANT_TEST_ODOO_DATABASE")
KEY = os.environ.get("INTENDANT_TEST_ODOO_PRODUIT_A_API_KEY")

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


@pytest.fixture
def draft(odoo: OdooClient) -> int:
    [move_id] = odoo.create(
        "account.move",
        [{"move_type": "in_invoice", "partner_id": _a_supplier(odoo), "ref": "TEST-BROUILLON"}],
    )
    return move_id


def test_edits_its_own_supplier_draft(odoo: OdooClient, draft: int) -> None:
    assert odoo.call("account.move", "write", ids=[draft], vals={"ref": "FA-2026-0042"}) is True


@pytest.mark.parametrize(
    ("vals", "reason"),
    [
        ({"state": "posted"}, "changement d'état interdit"),
        ({"state": "cancel"}, "changement d'état interdit"),
        ({"move_type": "out_invoice"}, "factures et avoirs fournisseur"),
        ({"auto_post": "at_date"}, "validation automatique"),
        ({"auto_post": "monthly", "auto_post_until": "2026-12-31"}, "validation automatique"),
    ],
)
def test_cannot_bypass_posting_by_writing_state_type_or_auto_post(
    odoo: OdooClient, draft: int, vals: dict[str, str], reason: str
) -> None:
    with pytest.raises(ErpInjectionError, match=reason):
        odoo.call("account.move", "write", ids=[draft], vals=vals)


def test_cannot_cancel_even_its_own_draft(odoo: OdooClient, draft: int) -> None:
    with pytest.raises(ErpInjectionError, match="n'annule aucune pièce"):
        odoo.call("account.move", "button_cancel", ids=[draft])


@pytest.mark.parametrize(
    ("values", "reason"),
    [
        ({"move_type": "out_invoice"}, "factures et avoirs fournisseur"),
        ({"move_type": "entry"}, "factures et avoirs fournisseur"),
        ({}, "préciser le type de pièce"),
        ({"move_type": "in_invoice", "auto_post": "at_date"}, "validation automatique"),
    ],
)
def test_creates_nothing_but_supplier_documents(
    odoo: OdooClient, values: dict[str, str], reason: str
) -> None:
    with pytest.raises(ErpInjectionError, match=reason):
        odoo.create("account.move", [values | {"partner_id": _a_supplier(odoo)}])


def test_cannot_touch_a_posted_invoice(odoo: OdooClient) -> None:
    posted = odoo.search_read("account.move", [["state", "=", "posted"]], ["id"], limit=1)
    if not posted:
        pytest.skip("aucune pièce validée dans cet Odoo : rien à protéger")
    move_id = posted[0]["id"]
    lines = odoo.search_read("account.move.line", [["move_id", "=", move_id]], ["id"], limit=1)
    attempts = [
        ("account.move", "write", {"ids": [move_id], "vals": {"ref": "modifiée"}}),
        ("account.move.line", "write", {"ids": [lines[0]["id"]], "vals": {"name": "modifiée"}}),
        ("account.move", "button_draft", {"ids": [move_id]}),
        ("account.move", "unlink", {"ids": [move_id]}),
    ]
    for model, method, params in attempts:
        with pytest.raises(ErpInjectionError, match="refusé"):
            odoo.call(model, method, **params)


@pytest.mark.parametrize(
    ("context", "reason"),
    [
        ({"default_auto_post": "at_date"}, "validation automatique"),
        (
            {"default_auto_post": "monthly", "default_auto_post_until": "2026-12-31"},
            "validation automatique",
        ),
        ({"default_state": "posted"}, "refusé"),  # règle d'enregistrement : brouillons seulement
    ],
)
def test_context_defaults_do_not_bypass_the_checks(
    odoo: OdooClient, context: dict[str, str], reason: str
) -> None:
    dated = {"invoice_date": "2026-03-01", "date": "2026-03-01"}  # sinon Odoo refuse avant nous
    values = {"move_type": "in_invoice", "partner_id": _a_supplier(odoo)} | dated
    with pytest.raises(ErpInjectionError, match=reason):
        odoo.call("account.move", "create", vals_list=[values], context=context)


def test_a_context_default_type_does_not_bypass_the_checks(odoo: OdooClient) -> None:
    with pytest.raises(ErpInjectionError, match="factures et avoirs fournisseur"):
        odoo.call(
            "account.move",
            "create",
            vals_list=[{"partner_id": _a_supplier(odoo)}],
            context={"default_move_type": "out_invoice"},
        )
