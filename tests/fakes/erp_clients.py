"""Clients Odoo et ERPNext simulés en mémoire : ils imitent juste assez le comportement des vrais
ERP (création, recherche par domaine ou filtre, confirmation, réception) pour faire passer aux
adaptateurs la suite de contrat de `ErpInjector` sans réseau. Les vrais ERP la passent aussi,
dans le workflow nocturne « Démo ERP »."""

from __future__ import annotations

import itertools
from collections.abc import Mapping, Sequence
from typing import Any

_RELATIONS = ("purchase_id", "product_id", "order_id", "picking_id", "partner_id")


class FakeOdooClient:
    def __init__(self) -> None:
        self._ids = itertools.count(1)
        self.records: dict[str, dict[int, dict[str, Any]]] = {}
        for model, values in (
            ("res.country", [{"code": "FR"}, {"code": "DE"}]),
            ("uom.uom", [{"name": n} for n in ("Units", "Hours", "kg", "L")]),
            ("account.analytic.plan", [{"name": "Unités organisationnelles"}]),
        ):
            self.create(model, values)

    # --- API de OdooClient --------------------------------------------------------------

    def call(self, model: str, method: str, **params: Any) -> Any:
        if method == "search_read":
            return self.search_read(model, params["domain"], params["fields"])
        handler = getattr(self, f"_{method}")
        return handler(model, **{k: v for k, v in params.items() if k != "context"})

    def search_read(
        self, model: str, domain: list[Any], fields: list[str], **_params: Any
    ) -> list[dict[str, Any]]:
        rows = [r for r in self.records.get(model, {}).values() if self._matches(r, domain)]
        return [{f: self._out(f, r.get(f)) for f in fields} for r in rows]

    def create(self, model: str, values: Sequence[Mapping[str, Any]]) -> list[int]:
        ids = []
        for vals in values:
            record_id = next(self._ids)
            record = {k: v for k, v in vals.items() if k != "order_line"} | {"id": record_id}
            if model == "purchase.order":
                record["state"] = "draft"
                for _, _, line in vals.get("order_line", []):
                    self.create(
                        "purchase.order.line", [line | {"order_id": record_id, "qty_received": 0}]
                    )
            self.records.setdefault(model, {})[record_id] = record
            ids.append(record_id)
        return ids

    # --- Méthodes métier ----------------------------------------------------------------

    def _button_confirm(self, model: str, ids: list[int]) -> None:
        for order_id in ids:
            self.records[model][order_id]["state"] = "purchase"
            goods = [
                line
                for line in self.records["purchase.order.line"].values()
                if line["order_id"] == order_id and not self._service(line["product_id"])
            ]
            if goods:
                [picking] = self.create(
                    "stock.picking",
                    [
                        {
                            "purchase_id": order_id,
                            "state": "assigned",
                            "picking_type_code": "incoming",
                        }
                    ],
                )
                self.create(
                    "stock.move",
                    [{"picking_id": picking, "product_id": g["product_id"]} for g in goods],
                )

    def _write(self, model: str, ids: list[int], vals: Mapping[str, Any]) -> None:
        for record_id in ids:
            self.records[model][record_id].update(vals)

    def _button_validate(self, model: str, ids: list[int]) -> None:
        for picking_id in ids:
            picking = self.records[model][picking_id]
            picking["state"] = "done"
            for move in self.records["stock.move"].values():
                if move["picking_id"] != picking_id:
                    continue
                for line in self.records["purchase.order.line"].values():
                    if (line["order_id"], line["product_id"]) == (
                        picking["purchase_id"],
                        move["product_id"],
                    ):
                        line["qty_received"] = move.get("quantity", 0)

    # --- Outils -------------------------------------------------------------------------

    def _service(self, product_id: int) -> bool:
        return bool(self.records["product.product"][product_id]["type"] == "service")

    def _value(self, record: Mapping[str, Any], field: str) -> Any:
        if field == "product_id.type":
            return self.records["product.product"][record["product_id"]]["type"]
        return record.get(field)

    def _matches(self, record: Mapping[str, Any], domain: list[Any]) -> bool:
        for field, operator, expected in domain:
            value = self._value(record, field)
            if operator == "=" and value != expected:
                return False
            if operator == "in" and value not in expected:
                return False
        return True

    @staticmethod
    def _out(field: str, value: Any) -> Any:
        return [value, "simulé"] if field in _RELATIONS and value is not None else value


class FakeErpNextClient:
    def __init__(self, company: str = "Exemple Deutschland GmbH") -> None:
        self._numbers = itertools.count(1)
        self.docs: dict[str, dict[str, dict[str, Any]]] = {
            "Company": {company: {"name": company, "abbr": "EDG"}}
        }

    def find(self, doctype: str, filters: list[Any], fields: list[str]) -> list[dict[str, Any]]:
        rows = [
            d
            for d in self.docs.get(doctype, {}).values()
            if all(d.get(f) == v if op == "=" else d.get(f) in v for f, op, v in filters)
        ]
        return [{f: d.get(f) for f in fields} for d in rows]

    def get(self, doctype: str, name: str) -> dict[str, Any]:
        return dict(self.docs[doctype][name])

    def insert(self, doc: Mapping[str, Any]) -> dict[str, Any]:
        doctype = doc["doctype"]
        name = self._name(doc)
        stored = dict(doc) | {"name": name}
        if "items" in doc:
            stored["items"] = [
                item | {"name": f"{name}-{i}"} for i, item in enumerate(doc["items"])
            ]
        self.docs.setdefault(doctype, {})[name] = stored
        return dict(stored)

    def insert_many(self, docs: Sequence[Mapping[str, Any]]) -> list[str]:
        return [self.insert(doc)["name"] for doc in docs]

    def _name(self, doc: Mapping[str, Any]) -> str:
        if doc["doctype"] == "Item":
            return str(doc["item_code"])
        if doc["doctype"] == "Cost Center":
            return f"{doc['cost_center_name']} - EDG"
        return f"{doc['doctype'][:3].upper()}-{next(self._numbers):05d}"
