"""Appels ERP bornés aux consultations et à la création de brouillons."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from http import HTTPStatus
from typing import Any
from urllib.parse import quote, urlsplit

import urllib3

from intendant.documents.domain.draft import DraftError, SupplierDraft

_HTTP = urllib3.PoolManager()


@dataclass(frozen=True, slots=True)
class DraftHttp:
    url: str
    headers: dict[str, str] = field(repr=False)

    def __post_init__(self) -> None:
        parsed = urlsplit(self.url)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise DraftError("endpoint_erp_invalide")

    def read(self, path: str, **fields: str) -> Any:
        return self._request("GET", path, fields=fields)

    def call(self, path: str, body: dict[str, Any]) -> Any:
        return self._request("POST", path, json=body)

    def _request(self, method: str, path: str, **data: Any) -> Any:
        try:
            response = _HTTP.request(
                method,
                f"{self.url.rstrip('/')}{path}",
                headers=self.headers,
                timeout=urllib3.Timeout(total=5),
                redirect=False,
                retries=False,
                **data,
            )
            if not HTTPStatus.OK <= response.status < HTTPStatus.MULTIPLE_CHOICES:
                raise DraftError("requete_erp_refusee")
            return response.json()
        except (urllib3.exceptions.HTTPError, OSError, ValueError):
            raise DraftError("erp_indisponible") from None


@dataclass(frozen=True, slots=True)
class OdooDrafts:
    http: DraftHttp
    expense_account: int
    tax_id: int | None = None

    def save(self, _unit: str, draft: SupplierDraft) -> str:
        existing = self._find(draft.key)
        if existing:
            return existing
        partner = _one(
            self._search("res.partner", [["vat", "=", draft.vat]], ["id"]),
            "fournisseur_erp_inconnu",
        )
        currency = _one(
            self._search("res.currency", [["name", "=", "EUR"]], ["id"]), "devise_non_geree"
        )
        tax_ids = self._tax(draft)
        values: dict[str, Any] = {
            "state": "draft",
            "move_type": "in_invoice",
            "auto_post": "no",
            "x_intendant_draft_key": draft.key,
            "partner_id": partner["id"],
            "ref": draft.number,
            "invoice_date": draft.day,
            "currency_id": currency["id"],
            "invoice_line_ids": [
                [
                    0,
                    0,
                    {
                        "name": f"Facture fournisseur {draft.number}",
                        "quantity": 1,
                        "price_unit": str(draft.net),
                        "account_id": self.expense_account,
                        "tax_ids": [[6, 0, tax_ids]],
                    },
                ]
            ],
        }
        if draft.due:
            values["invoice_date_due"] = draft.due
        try:
            created = self.http.call("/json/2/account.move/create", {"vals_list": [values]})
            return _created_odoo_reference(created)
        except DraftError:
            if existing := self._find(draft.key):
                return existing
            raise

    def _search(
        self,
        model: str,
        domain: list[list[Any]],
        fields: list[str],
        limit: int = 2,
    ) -> list[dict[str, Any]]:
        return _rows(
            self.http.call(
                f"/json/2/{model}/search_read", {"domain": domain, "fields": fields, "limit": limit}
            )
        )

    def _find(self, key: str) -> str | None:
        rows = self._search("account.move", [["x_intendant_draft_key", "=", key]], ["id", "state"])
        if not rows:
            return None
        row = _one(rows, "reference_erp_ambigue")
        # Une facture déjà comptabilisée peut être invisible au compte brouillon.
        # La contrainte unique continue à bloquer une seconde création dans ce cas.
        return _odoo_reference(row)

    def _tax(self, draft: SupplierDraft) -> list[int]:
        if not draft.tax:
            return []
        domain: list[list[Any]] = [
            ["type_tax_use", "=", "purchase"],
            ["amount_type", "=", "percent"],
        ]
        if self.tax_id is not None:
            domain.append(["id", "=", self.tax_id])
        rows = self._search(
            "account.tax",
            domain,
            ["id", "amount", "price_include"],
            limit=100,
        )
        matches = [
            row
            for row in rows
            if not row.get("price_include") and _tax_matches(draft, row.get("amount"))
        ]
        tax_id = _one(matches, "taxe_erp_non_identifiee").get("id")
        if type(tax_id) is not int:
            raise DraftError("reponse_erp_invalide")
        return [tax_id]


@dataclass(frozen=True, slots=True)
class ErpNextDrafts:
    http: DraftHttp
    company: str
    expense_account: str
    tax_account: str

    def save(self, _unit: str, draft: SupplierDraft) -> str:
        if existing := self._find(draft.key):
            return existing
        rows = self._list("Supplier", [["tax_id", "=", draft.vat]], ["name"])
        supplier = _one(rows, "fournisseur_erp_inconnu").get("name")
        if not isinstance(supplier, str) or not supplier:
            raise DraftError("reponse_erp_invalide")
        values: dict[str, Any] = {
            "docstatus": 0,
            "supplier": supplier,
            "company": self.company,
            "intendant_ref": draft.key,
            "bill_no": draft.number,
            "bill_date": draft.day,
            "currency": "EUR",
            "update_stock": 0,
            "is_paid": 0,
            "items": [
                {
                    "item_name": f"Lieferantenrechnung {draft.number}",
                    "description": f"Lieferantenrechnung {draft.number}",
                    "qty": 1,
                    "uom": "Nos",
                    "conversion_factor": 1,
                    "rate": str(draft.net),
                    "expense_account": self.expense_account,
                }
            ],
            "taxes": [],
        }
        if draft.due:
            values["due_date"] = draft.due
        if draft.tax:
            values["taxes"] = [
                {
                    "charge_type": "Actual",
                    "category": "Total",
                    "add_deduct_tax": "Add",
                    "account_head": self.tax_account,
                    "description": "Vorsteuer",
                    "tax_amount": str(draft.tax),
                }
            ]
        try:
            response = self.http.call("/api/resource/Purchase%20Invoice", values)
            return _frappe_reference(_data(response))
        except DraftError:
            if existing := self._find(draft.key):
                return existing
            raise

    def _list(
        self, doctype: str, filters: list[list[str]], fields: list[str]
    ) -> list[dict[str, Any]]:
        response = self.http.read(
            f"/api/resource/{quote(doctype)}",
            filters=json.dumps(filters),
            fields=json.dumps(fields),
            limit_page_length="2",
        )
        return _rows(_data(response))

    def _find(self, key: str) -> str | None:
        rows = self._list("Purchase Invoice", [["intendant_ref", "=", key]], ["name", "docstatus"])
        return _frappe_reference(_one(rows, "reference_erp_ambigue")) if rows else None


def _data(value: Any) -> Any:
    if not isinstance(value, dict) or "data" not in value:
        raise DraftError("reponse_erp_invalide")
    return value["data"]


def _rows(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
        raise DraftError("reponse_erp_invalide")
    return value


def _one(rows: list[dict[str, Any]], error: str) -> dict[str, Any]:
    if len(rows) != 1:
        raise DraftError(error)
    return rows[0]


def _odoo_reference(row: dict[str, Any]) -> str:
    if row.get("state") != "draft" or type(row.get("id")) is not int:
        raise DraftError("brouillon_erp_indisponible")
    return str(row["id"])


def _frappe_reference(row: Any) -> str:
    if not isinstance(row, dict) or row.get("docstatus") != 0:
        raise DraftError("brouillon_erp_indisponible")
    name = row.get("name")
    if not isinstance(name, str) or not name.strip():
        raise DraftError("reponse_erp_invalide")
    return name


def _tax_matches(draft: SupplierDraft, rate: Any) -> bool:
    try:
        tax = (draft.net * Decimal(str(rate)) / 100).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
    except InvalidOperation:
        return False
    return tax == draft.tax


def _created_odoo_reference(created: Any) -> str:
    if isinstance(created, list) and len(created) == 1 and type(created[0]) is int:
        return str(created[0])
    raise DraftError("reponse_erp_invalide")
