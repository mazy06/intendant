"""Couche HTTP des clients Odoo (JSON-2) et ERPNext (REST de Frappe) contre un serveur local :
authentification, forme des requêtes, et traduction des erreurs en `ErpInjectionError`."""

from __future__ import annotations

import json
from collections.abc import Iterator
from urllib.parse import parse_qs, urlsplit

import pytest

from intendant.demo.application.inject import ErpInjectionError
from intendant.demo.infrastructure.erpnext import ErpNextClient
from intendant.demo.infrastructure.odoo import OdooClient
from tests.fakes.http import CannedServer, canned_http_server

pytestmark = pytest.mark.contract


@pytest.fixture
def server() -> Iterator[CannedServer]:
    with canned_http_server() as state:
        yield state


def test_odoo_posts_named_parameters_with_the_api_key(server: CannedServer) -> None:
    server.body = b"[7, 8]"

    ids = OdooClient(server.url, "exemple-france", "cle").create(
        "res.partner", [{"name": "A"}, {"name": "B"}]
    )

    assert ids == [7, 8]
    [request] = server.requests
    assert (request.method, request.path) == ("POST", "/json/2/res.partner/create")
    assert request.headers["Authorization"] == "bearer cle"
    assert request.headers["X-Odoo-Database"] == "exemple-france"
    assert json.loads(request.body) == {"vals_list": [{"name": "A"}, {"name": "B"}]}


def test_odoo_creates_nothing_without_a_call(server: CannedServer) -> None:
    assert OdooClient(server.url, "base", "cle").create("res.partner", []) == []
    assert server.requests == []


def test_odoo_refusal_carries_odoo_message(server: CannedServer) -> None:
    server.status, server.body = 403, json.dumps({"message": "Accès refusé au modèle"}).encode()

    with pytest.raises(
        ErpInjectionError, match=r"res.partner.create refusé \(Accès refusé au modèle\)"
    ):
        OdooClient(server.url, "base", "cle").create("res.partner", [{"name": "A"}])


def test_odoo_refusal_without_json_gives_the_http_status(server: CannedServer) -> None:
    server.status, server.body = 502, b"<html>Bad gateway</html>"

    with pytest.raises(ErpInjectionError, match="HTTP 502"):
        OdooClient(server.url, "base", "cle").call("res.partner", "search_read")


def test_erpnext_authenticates_with_key_and_secret_and_reads_data(server: CannedServer) -> None:
    server.body = json.dumps({"data": [{"name": "SUP-1"}]}).encode()

    rows = ErpNextClient(server.url, "cle", "secret").find(
        "Supplier", [["intendant_ref", "in", ["F1"]]], ["name"]
    )

    assert rows == [{"name": "SUP-1"}]
    [request] = server.requests
    url = urlsplit(request.path)
    assert url.path == "/api/resource/Supplier"
    assert json.loads(parse_qs(url.query)["filters"][0]) == [["intendant_ref", "in", ["F1"]]]
    assert request.headers["Authorization"] == "token cle:secret"


def test_erpnext_inserts_many_by_batches_of_200(server: CannedServer) -> None:
    server.body = json.dumps({"message": ["X"] * 200}).encode()

    names = ErpNextClient(server.url, "cle", "secret").insert_many(
        [{"doctype": "Item", "item_code": str(i)} for i in range(201)]
    )

    assert len(server.requests) == 2
    assert {r.path for r in server.requests} == {"/api/method/frappe.client.insert_many"}
    assert len(names) == 400  # réponse fixe du serveur : 200 noms par appel


def test_erpnext_refusal_carries_server_messages(server: CannedServer) -> None:
    messages = json.dumps([json.dumps({"message": "Supplier A already exists"})])
    server.status, server.body = 409, json.dumps({"_server_messages": messages}).encode()

    with pytest.raises(
        ErpInjectionError, match=r"POST /api/resource/Supplier refusé \(Supplier A already exists\)"
    ):
        ErpNextClient(server.url, "cle", "secret").insert({"doctype": "Supplier"})


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        (json.dumps({"exception": "PermissionError: refusé"}), "PermissionError"),
        ("pas du json", "HTTP 403"),
    ],
)
def test_erpnext_refusal_without_server_messages(
    server: CannedServer, body: str, reason: str
) -> None:
    server.status, server.body = 403, body.encode()

    with pytest.raises(ErpInjectionError, match=reason):
        ErpNextClient(server.url, "cle", "secret").get("Supplier", "SUP-1")


def test_an_unreachable_odoo_is_reported() -> None:
    with pytest.raises(ErpInjectionError, match="Odoo injoignable"):
        OdooClient("http://127.0.0.1:9", "base", "cle", timeout=2).call(
            "res.partner", "search_read"
        )


def test_an_unreachable_erpnext_is_reported() -> None:
    with pytest.raises(ErpInjectionError, match="ERPNext injoignable"):
        ErpNextClient("http://127.0.0.1:9", "cle", "secret", timeout=2).get("Company", "X")


def test_erpnext_updates_a_document_with_put(server: CannedServer) -> None:
    server.body = json.dumps({"data": {"name": "PINV-1", "docstatus": 0}}).encode()

    doc = ErpNextClient(server.url, "cle", "secret").update(
        "Purchase Invoice", "PINV-1", {"bill_no": "A"}
    )

    assert doc["name"] == "PINV-1"
    [request] = server.requests
    assert (request.method, request.path) == ("PUT", "/api/resource/Purchase%20Invoice/PINV-1")
    assert json.loads(request.body) == {"bill_no": "A"}
