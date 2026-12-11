"""Injection dans Odoo 19 par l'API JSON-2 (`/json/2/<modèle>/<méthode>`, clé d'API en en-tête),
qui remplace XML-RPC, déprécié depuis Odoo 19 (ADR-0014).

Clés métier, qui rendent l'injection rejouable :
- fournisseur : `res.partner.ref` = identifiant du fournisseur ;
- produit : `product.product.default_code` = référence (SKU) ;
- UO : compte analytique du plan « Unités organisationnelles », nommé par le chemin d'UO ;
- commande : `purchase.order.name` = numéro de commande ; réception : bon de réception de la
  commande, renommé du numéro de réception et validé sans reliquat.

Chaque type d'objet est lu en une requête puis les absents créés en une requête : le nombre
d'appels est O(commandes), pas O(objets). Les prestations (unité H) sont des services : leur
réception est la quantité reçue saisie sur la ligne de commande.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Protocol

from intendant.demo.application.inject import ErpInjectionError
from intendant.demo.domain.injection import (
    EntityLoad,
    Injected,
    InjectionReport,
    PurchaseToInject,
)
from intendant.demo.domain.model import Party, Product

ANALYTIC_PLAN = "Unités organisationnelles"
SERVICE_UNIT = "H"
# Unité du générateur → nom de l'unité Odoo (langue en_US, celle des données de base).
_UOM = {"PCE": "Units", "H": "Hours", "KG": "kg", "L": "L"}
_LANGUAGE = {"FR": "fr_FR", "DE": "de_DE"}
_NO_BACKORDER = {"skip_backorder": True, "cancel_backorder": True}


class OdooApi(Protocol):
    def call(self, model: str, method: str, **params: Any) -> Any: ...

    def search_read(
        self, model: str, domain: list[Any], fields: list[str], **params: Any
    ) -> list[dict[str, Any]]: ...

    def create(self, model: str, values: Sequence[Mapping[str, Any]]) -> list[int]: ...


class OdooClient:
    """Appels JSON-2 : un `POST` par méthode, paramètres nommés, réponse JSON."""

    def __init__(self, url: str, database: str, api_key: str, timeout: float = 60) -> None:
        self._url = url.rstrip("/")
        self._headers = {
            "Authorization": f"bearer {api_key}",
            "X-Odoo-Database": database,
            "Content-Type": "application/json; charset=utf-8",
        }
        self._timeout = timeout

    def call(self, model: str, method: str, **params: Any) -> Any:
        request = urllib.request.Request(  # noqa: S310 - URL de configuration, http(s) seulement
            f"{self._url}/json/2/{model}/{method}",
            data=json.dumps(params).encode("utf-8"),
            headers=self._headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:  # noqa: S310
                return json.loads(response.read() or b"null")
        except urllib.error.HTTPError as error:
            raise ErpInjectionError(f"Odoo : {model}.{method} refusé ({_reason(error)})") from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise ErpInjectionError(f"Odoo injoignable ({self._url}) : {error}") from error

    def search_read(
        self, model: str, domain: list[Any], fields: list[str], **params: Any
    ) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = self.call(
            model, "search_read", domain=domain, fields=fields, **params
        )
        return result

    def create(self, model: str, values: Sequence[Mapping[str, Any]]) -> list[int]:
        if not values:
            return []
        ids: list[int] = self.call(model, "create", vals_list=list(values))
        return ids


def _reason(error: urllib.error.HTTPError) -> str:
    try:
        return str(json.loads(error.read())["message"])
    except (ValueError, KeyError, TypeError):
        return f"HTTP {error.code}"


class OdooInjector:
    def __init__(self, client: OdooApi) -> None:
        self._odoo = client

    @property
    def name(self) -> str:
        return "odoo"

    def inject(self, load: EntityLoad) -> InjectionReport:
        report = InjectionReport(load.entity, self.name)
        partners = self._suppliers(load, report)
        products = self._products(load, report)
        accounts = self._org_units(load.org_units, report)
        orders = self._orders(load.purchases, partners, products, accounts, report)
        self._receipts(load.purchases, orders, products, report)
        return report

    # --- Référentiels -------------------------------------------------------------------

    def _suppliers(self, load: EntityLoad, report: InjectionReport) -> dict[str, int]:
        countries = self._ids("res.country", "code", {s.country for s in load.suppliers})
        return self._ensure(
            "res.partner",
            "ref",
            {s.id: _partner(s, countries[s.country]) for s in load.suppliers},
            Injected.SUPPLIERS,
            report,
        )

    def _products(self, load: EntityLoad, report: InjectionReport) -> dict[str, int]:
        units = self._ids("uom.uom", "name", set(_UOM.values()), lang="en_US")
        language = _LANGUAGE.get(load.country, "fr_FR")
        return self._ensure(
            "product.product",
            "default_code",
            {p.sku: _product(p, units[_UOM[p.unit]], language) for p in load.products},
            Injected.PRODUCTS,
            report,
        )

    def _org_units(self, org_units: Iterable[str], report: InjectionReport) -> dict[str, int]:
        [plan] = self._odoo.search_read(
            "account.analytic.plan", [["name", "=", ANALYTIC_PLAN]], ["id"]
        ) or [{"id": None}]
        if plan["id"] is None:
            raise ErpInjectionError(f"Odoo : plan analytique « {ANALYTIC_PLAN} » absent")
        return self._ensure(
            "account.analytic.account",
            "name",
            {path: {"name": path, "plan_id": plan["id"]} for path in org_units},
            Injected.ORG_UNITS,
            report,
        )

    def _ensure(
        self,
        model: str,
        key: str,
        wanted: Mapping[str, Mapping[str, Any]],
        kind: Injected,
        report: InjectionReport,
    ) -> dict[str, int]:
        """Identifiant Odoo de chaque clé de `wanted`, après création des absents."""
        existing = self._ids(model, key, set(wanted))
        missing = [k for k in wanted if k not in existing]
        for _ in existing:
            report.count(kind, new=False)
        for k, record_id in zip(
            missing, self._odoo.create(model, [wanted[k] for k in missing]), strict=True
        ):
            existing[k] = record_id
            report.count(kind, new=True)
        return existing

    def _ids(self, model: str, key: str, values: set[str], lang: str = "") -> dict[str, int]:
        context = {"lang": lang, "active_test": False} if lang else {"active_test": False}
        rows = self._odoo.search_read(
            model, [[key, "in", sorted(values)]], ["id", key], context=context
        )
        return {row[key]: row["id"] for row in rows if row[key] in values}

    # --- Commandes et réceptions --------------------------------------------------------

    def _orders(
        self,
        purchases: Sequence[PurchaseToInject],
        partners: Mapping[str, int],
        products: Mapping[str, int],
        accounts: Mapping[str, int],
        report: InjectionReport,
    ) -> dict[str, int]:
        wanted = {
            p.order_number: _order(p, partners, products, accounts[p.org_unit]) for p in purchases
        }
        orders = self._ensure("purchase.order", "name", wanted, Injected.ORDERS, report)
        drafts = self._odoo.search_read(
            "purchase.order",
            [["id", "in", sorted(orders.values())], ["state", "in", ["draft", "sent"]]],
            ["id"],
        )
        if drafts:
            self._odoo.call("purchase.order", "button_confirm", ids=[d["id"] for d in drafts])
        return orders

    def _receipts(
        self,
        purchases: Sequence[PurchaseToInject],
        orders: Mapping[str, int],
        products: Mapping[str, int],
        report: InjectionReport,
    ) -> None:
        pickings = {
            p["purchase_id"][0]: p
            for p in self._odoo.search_read(
                "stock.picking",
                [
                    ["purchase_id", "in", sorted(orders.values())],
                    ["picking_type_code", "=", "incoming"],
                ],
                ["id", "state", "purchase_id"],
            )
        }
        for purchase in purchases:
            order_id = orders[purchase.order_number]
            picking = pickings.get(order_id)
            done = picking is None or picking["state"] in ("done", "cancel")
            if done and self._services_received(order_id):
                report.count(Injected.RECEIPTS, new=False)
                continue
            received = {products[r.sku]: r.received for r in purchase.received}
            if picking is not None and not done:
                self._validate(picking["id"], purchase, received)
            self._receive_services(order_id, received)
            report.count(Injected.RECEIPTS, new=True)

    def _validate(
        self, picking_id: int, purchase: PurchaseToInject, received: Mapping[int, int]
    ) -> None:
        moves = self._odoo.search_read(
            "stock.move", [["picking_id", "=", picking_id]], ["id", "product_id"]
        )
        for move in moves:
            self._odoo.call(
                "stock.move",
                "write",
                ids=[move["id"]],
                vals={"quantity": received.get(move["product_id"][0], 0), "picked": True},
            )
        self._odoo.call(
            "stock.picking",
            "write",
            ids=[picking_id],
            vals={"name": purchase.receipt_number},
        )
        self._odoo.call(
            "stock.picking",
            "button_validate",
            ids=[picking_id],
            context=_NO_BACKORDER | {"picking_ids_not_to_backorder": [picking_id]},
        )
        self._odoo.call(
            "stock.picking",
            "write",
            ids=[picking_id],
            vals={"date_done": f"{purchase.receipt_date.isoformat()} 12:00:00"},
        )

    def _service_lines(self, order_id: int) -> list[dict[str, Any]]:
        return self._odoo.search_read(
            "purchase.order.line",
            [["order_id", "=", order_id], ["product_id.type", "=", "service"]],
            ["id", "product_id", "qty_received"],
        )

    def _services_received(self, order_id: int) -> bool:
        return all(line["qty_received"] for line in self._service_lines(order_id))

    def _receive_services(self, order_id: int, received: Mapping[int, int]) -> None:
        for line in self._service_lines(order_id):
            self._odoo.call(
                "purchase.order.line",
                "write",
                ids=[line["id"]],
                vals={"qty_received": received.get(line["product_id"][0], 0)},
            )


def _partner(supplier: Party, country_id: int) -> dict[str, Any]:
    return {
        "name": supplier.name,
        "ref": supplier.id,
        "is_company": True,
        "supplier_rank": 1,
        "street": supplier.street,
        "zip": supplier.postal_code,
        "city": supplier.city,
        "country_id": country_id,
        "email": supplier.email,
        "vat": supplier.vat_number,
        "company_registry": supplier.siren or False,
        "bank_ids": [[0, 0, {"acc_number": supplier.iban}]],
        "comment": "Fournisseur fictif (données de démonstration Intendant)",
    }


def _product(product: Product, uom_id: int, language: str) -> dict[str, Any]:
    service = product.unit == SERVICE_UNIT
    return {
        "name": product.label_de if language == "de_DE" else product.label_fr,
        "default_code": product.sku,
        "type": "service" if service else "consu",
        "is_storable": not service,
        "purchase_ok": True,
        "uom_id": uom_id,
        "standard_price": float(product.unit_price),
    }


def _order(
    purchase: PurchaseToInject,
    partners: Mapping[str, int],
    products: Mapping[str, int],
    account_id: int,
) -> dict[str, Any]:
    moment = f"{purchase.order_date.isoformat()} 09:00:00"
    return {
        "name": purchase.order_number,
        "partner_id": partners[purchase.supplier],
        "date_order": moment,
        "date_planned": moment,
        "order_line": [
            [
                0,
                0,
                {
                    "product_id": products[line.sku],
                    "product_qty": line.quantity,
                    "price_unit": float(line.unit_price),
                    "analytic_distribution": {str(account_id): 100},
                },
            ]
            for line in purchase.lines
        ],
    }
