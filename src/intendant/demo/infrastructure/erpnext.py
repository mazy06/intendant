"""Injection dans ERPNext v16 par l'API REST de Frappe (`/api/resource`, `/api/method`), avec la
clé et le secret d'API du compte technique en en-tête (ADR-0014).

Clés métier, qui rendent l'injection rejouable :
- fournisseur, commande, réception : champ personnalisé `intendant_ref` (créé par setup.py) ;
- produit : `item_code` = référence (SKU) ;
- UO : centre de coût nommé par le chemin d'UO, sous le centre de coût racine de la société.

Référentiels lus en une requête et créés par lots (`frappe.client.insert_many`) ; commandes et
réceptions créées une à une, validées à la création (`docstatus` 1), donc jamais laissées en
brouillon par une interruption. Une réception ne porte que les lignes effectivement reçues.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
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

COMPANY = "Exemple Deutschland GmbH"
BANK = "Fiktivbank"
SUPPLIER_GROUP = "Fiktive Lieferanten"
SERVICE_UNIT = "H"
_UOM = {"PCE": "Nos", "H": "Hour", "KG": "Kg", "L": "Litre"}
_COUNTRY = {"DE": "Germany", "FR": "France"}
_BATCH = 200  # limite de frappe.client.insert_many


class ErpNextApi(Protocol):
    def find(self, doctype: str, filters: list[Any], fields: list[str]) -> list[dict[str, Any]]: ...

    def get(self, doctype: str, name: str) -> dict[str, Any]: ...

    def insert(self, doc: Mapping[str, Any]) -> dict[str, Any]: ...

    def insert_many(self, docs: Sequence[Mapping[str, Any]]) -> list[str]: ...


class ErpNextClient:
    def __init__(self, url: str, api_key: str, api_secret: str, timeout: float = 60) -> None:
        self._url = url.rstrip("/")
        self._headers = {
            "Authorization": f"token {api_key}:{api_secret}",
            "Accept": "application/json",
            "Content-Type": "application/json; charset=utf-8",
        }
        self._timeout = timeout

    def find(self, doctype: str, filters: list[Any], fields: list[str]) -> list[dict[str, Any]]:
        query = urllib.parse.urlencode(
            {"filters": json.dumps(filters), "fields": json.dumps(fields), "limit_page_length": 0}
        )
        rows: list[dict[str, Any]] = self._send("GET", f"/api/resource/{_quote(doctype)}?{query}")
        return rows

    def get(self, doctype: str, name: str) -> dict[str, Any]:
        doc: dict[str, Any] = self._send("GET", f"/api/resource/{_quote(doctype)}/{_quote(name)}")
        return doc

    def insert(self, doc: Mapping[str, Any]) -> dict[str, Any]:
        created: dict[str, Any] = self._send("POST", f"/api/resource/{_quote(doc['doctype'])}", doc)
        return created

    def update(self, doctype: str, name: str, values: Mapping[str, Any]) -> dict[str, Any]:
        path = f"/api/resource/{_quote(doctype)}/{_quote(name)}"
        updated: dict[str, Any] = self._send("PUT", path, values)
        return updated

    def insert_many(self, docs: Sequence[Mapping[str, Any]]) -> list[str]:
        """Noms des documents créés, dans l'ordre de `docs`."""
        names: list[str] = []
        for start in range(0, len(docs), _BATCH):
            batch = list(docs[start : start + _BATCH])
            names += self._send(
                "POST", "/api/method/frappe.client.insert_many", {"docs": json.dumps(batch)}
            )
        return names

    def _send(self, method: str, path: str, body: Mapping[str, Any] | None = None) -> Any:
        request = urllib.request.Request(  # noqa: S310 - URL de configuration, http(s) seulement
            self._url + path,
            data=None if body is None else json.dumps(body).encode("utf-8"),
            headers=self._headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:  # noqa: S310
                payload = json.loads(response.read())
        except urllib.error.HTTPError as error:
            raise ErpInjectionError(
                f"ERPNext : {method} {path.split('?', maxsplit=1)[0]} refusé ({_reason(error)})"
            ) from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise ErpInjectionError(f"ERPNext injoignable ({self._url}) : {error}") from error
        return payload.get("data", payload.get("message"))


def _quote(segment: str) -> str:
    return urllib.parse.quote(segment, safe="")


def _reason(error: urllib.error.HTTPError) -> str:
    try:
        payload = json.loads(error.read())
    except ValueError:
        return f"HTTP {error.code}"
    messages = payload.get("_server_messages")
    if messages:
        return "; ".join(json.loads(m).get("message", "") for m in json.loads(messages))
    return str(payload.get("exception") or payload.get("exc_type") or f"HTTP {error.code}")


class ErpNextInjector:
    def __init__(self, client: ErpNextApi, company: str = COMPANY) -> None:
        self._erp = client
        self._company = company

    @property
    def name(self) -> str:
        return "erpnext"

    def inject(self, load: EntityLoad) -> InjectionReport:
        report = InjectionReport(load.entity, self.name)
        company = self._erp.get("Company", self._company)
        abbr = company["abbr"]
        context = _Context(
            company=self._company,
            warehouse=f"Stores - {abbr}",
            root_cost_center=f"{self._company} - {abbr}",
        )
        suppliers = self._suppliers(load.suppliers, report)
        self._products(load.products, report)
        cost_centers = self._cost_centers(load.org_units, context, report)
        orders = self._orders(load.purchases, suppliers, cost_centers, context, report)
        self._receipts(load.purchases, orders, context, report)
        return report

    # --- Référentiels -------------------------------------------------------------------

    def _existing(self, doctype: str, key: str, values: Iterable[str]) -> dict[str, str]:
        wanted = sorted(set(values))
        if not wanted:
            return {}
        rows = self._erp.find(doctype, [[key, "in", wanted]], ["name", key])
        return {row[key]: row["name"] for row in rows}

    def _create_missing(
        self,
        doctype: str,
        key: str,
        docs: Mapping[str, dict[str, Any]],
        kind: Injected,
        report: InjectionReport,
    ) -> dict[str, str]:
        """Nom ERPNext de chaque clé de `docs`, après création des absentes."""
        names = self._existing(doctype, key, docs)
        missing = [k for k in docs if k not in names]
        for _ in names:
            report.count(kind, new=False)
        created = self._erp.insert_many([{"doctype": doctype} | docs[k] for k in missing])
        for k, name in zip(missing, created, strict=True):
            names[k] = name
            report.count(kind, new=True)
        return names

    def _suppliers(self, suppliers: Sequence[Party], report: InjectionReport) -> dict[str, str]:
        names = self._create_missing(
            "Supplier",
            "intendant_ref",
            {s.id: _supplier(s) for s in suppliers},
            Injected.SUPPLIERS,
            report,
        )
        # Adresse et compte bancaire (IBAN) de chaque fournisseur qui n'en a pas encore : un
        # seul appel, donc une seule transaction, crée les deux.
        banked = (
            {
                row["party"]
                for row in self._erp.find(
                    "Bank Account",
                    [["party_type", "=", "Supplier"], ["party", "in", sorted(names.values())]],
                    ["party"],
                )
            }
            if names
            else set()
        )
        bare = [s for s in suppliers if names[s.id] not in banked]
        self._erp.insert_many(
            [_address(s, names[s.id]) for s in bare] + [_bank_account(s, names[s.id]) for s in bare]
        )
        return names

    def _products(self, products: Sequence[Product], report: InjectionReport) -> None:
        self._create_missing(
            "Item", "item_code", {p.sku: _item(p) for p in products}, Injected.PRODUCTS, report
        )

    def _cost_centers(
        self, org_units: Sequence[str], context: _Context, report: InjectionReport
    ) -> dict[str, str]:
        docs = {
            path: {
                "cost_center_name": path,
                "parent_cost_center": context.root_cost_center,
                "company": context.company,
                "is_group": 0,
            }
            for path in org_units
        }
        return self._create_missing(
            "Cost Center", "cost_center_name", docs, Injected.ORG_UNITS, report
        )

    # --- Commandes et réceptions --------------------------------------------------------

    def _orders(
        self,
        purchases: Sequence[PurchaseToInject],
        suppliers: Mapping[str, str],
        cost_centers: Mapping[str, str],
        context: _Context,
        report: InjectionReport,
    ) -> dict[str, str]:
        orders = self._existing(
            "Purchase Order", "intendant_ref", (p.order_number for p in purchases)
        )
        for purchase in purchases:
            if purchase.order_number in orders:
                report.count(Injected.ORDERS, new=False)
                continue
            doc = _order(purchase, suppliers, cost_centers[purchase.org_unit], context)
            orders[purchase.order_number] = self._erp.insert(doc)["name"]
            report.count(Injected.ORDERS, new=True)
        return orders

    def _receipts(
        self,
        purchases: Sequence[PurchaseToInject],
        orders: Mapping[str, str],
        context: _Context,
        report: InjectionReport,
    ) -> None:
        """Le fournisseur et le centre de coût de chaque réception sont ceux de sa commande."""
        receipts = self._existing(
            "Purchase Receipt", "intendant_ref", (p.receipt_number for p in purchases)
        )
        for purchase in purchases:
            if purchase.receipt_number in receipts:
                report.count(Injected.RECEIPTS, new=False)
                continue
            order = self._erp.get("Purchase Order", orders[purchase.order_number])
            doc = _receipt(purchase, order, context)
            self._erp.insert(doc)
            report.count(Injected.RECEIPTS, new=True)


class _Context:
    def __init__(self, company: str, warehouse: str, root_cost_center: str) -> None:
        self.company = company
        self.warehouse = warehouse
        self.root_cost_center = root_cost_center


def _supplier(supplier: Party) -> dict[str, Any]:
    return {
        "supplier_name": supplier.name,
        "intendant_ref": supplier.id,
        "supplier_group": SUPPLIER_GROUP,
        "supplier_type": "Company",
        "country": _COUNTRY.get(supplier.country, supplier.country),
        "tax_id": supplier.vat_number,
        "supplier_details": "Fournisseur fictif (données de démonstration Intendant)",
    }


def _address(supplier: Party, name: str) -> dict[str, Any]:
    return {
        "doctype": "Address",
        "address_title": supplier.name,
        "address_type": "Billing",
        "address_line1": supplier.street,
        "pincode": supplier.postal_code,
        "city": supplier.city,
        "country": _COUNTRY.get(supplier.country, supplier.country),
        "email_id": supplier.email,
        "is_primary_address": 1,
        "links": [{"link_doctype": "Supplier", "link_name": name}],
    }


def _bank_account(supplier: Party, name: str) -> dict[str, Any]:
    return {
        "doctype": "Bank Account",
        "account_name": f"{supplier.name} ({supplier.id})",  # unique : homonymes possibles
        "bank": BANK,
        "party_type": "Supplier",
        "party": name,
        "iban": supplier.iban,
        "is_default": 1,
    }


def _item(product: Product) -> dict[str, Any]:
    service = product.unit == SERVICE_UNIT
    return {
        "item_code": product.sku,
        "item_name": product.label_de,
        "description": product.label_de,
        "item_group": "Services" if service else "Products",
        "stock_uom": _UOM[product.unit],
        "is_stock_item": 0 if service else 1,
        "include_item_in_manufacturing": 0,
        "valuation_rate": float(product.unit_price),
        "standard_rate": float(product.unit_price),
    }


def _order(
    purchase: PurchaseToInject,
    suppliers: Mapping[str, str],
    cost_center: str,
    context: _Context,
) -> dict[str, Any]:
    day = purchase.order_date.isoformat()
    return {
        "doctype": "Purchase Order",
        "intendant_ref": purchase.order_number,
        "supplier": suppliers[purchase.supplier],
        "company": context.company,
        "transaction_date": day,
        "schedule_date": day,
        "set_warehouse": context.warehouse,
        "cost_center": cost_center,
        "items": [
            {
                "item_code": line.sku,
                "qty": line.quantity,
                "rate": float(line.unit_price),
                "schedule_date": day,
                "warehouse": context.warehouse,
                "cost_center": cost_center,
            }
            for line in purchase.lines
        ],
        "docstatus": 1,
    }


def _receipt(
    purchase: PurchaseToInject, order: Mapping[str, Any], context: _Context
) -> dict[str, Any]:
    received = {line.sku: line.received for line in purchase.received}
    cost_center = order["cost_center"]
    return {
        "doctype": "Purchase Receipt",
        "intendant_ref": purchase.receipt_number,
        "supplier": order["supplier"],
        "company": context.company,
        "posting_date": purchase.receipt_date.isoformat(),
        "set_posting_time": 1,
        "set_warehouse": context.warehouse,
        "cost_center": cost_center,
        "items": [
            {
                "item_code": item["item_code"],
                "qty": received[item["item_code"]],
                "rate": item["rate"],
                "purchase_order": order["name"],
                "purchase_order_item": item["name"],
                "warehouse": context.warehouse,
                "cost_center": cost_center,
            }
            for item in order["items"]
            if received.get(item["item_code"])
        ],
        "docstatus": 1,
    }
