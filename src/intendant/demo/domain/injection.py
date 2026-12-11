"""Ce qu'un ERP reçoit d'une entité du groupe fictif : fournisseurs, produits, UO, commandes et
réceptions. Les factures n'y sont pas : elles arrivent par le produit A, qui en crée les
brouillons. Chaque objet porte la clé métier qui rend l'injection rejouable (identifiant du
fournisseur, référence produit, chemin d'UO, numéro de commande)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum

from intendant.demo.domain.documents import Purchase
from intendant.demo.domain.model import DemoDataset, Party, Product


class Injected(StrEnum):
    SUPPLIERS = "fournisseurs"
    PRODUCTS = "produits"
    ORG_UNITS = "uo"
    ORDERS = "commandes"
    RECEIPTS = "receptions"


@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price: Decimal


@dataclass(frozen=True)
class ReceivedLine:
    sku: str
    received: int


@dataclass(frozen=True)
class PurchaseToInject:
    """Commande confirmée puis réceptionnée (`received` peut être partiel)."""

    order_number: str
    order_date: date
    supplier: str
    org_unit: str
    lines: tuple[OrderLine, ...]
    receipt_number: str
    receipt_date: date
    received: tuple[ReceivedLine, ...]


@dataclass(frozen=True)
class EntityLoad:
    """Tout ce qu'une entité injecte dans son ERP, dans l'ordre des dépendances."""

    entity: str
    country: str
    suppliers: tuple[Party, ...]
    products: tuple[Product, ...]
    org_units: tuple[str, ...]
    purchases: tuple[PurchaseToInject, ...]

    @classmethod
    def of(
        cls,
        buyer: Party,
        suppliers: Iterable[Party],
        products: tuple[Product, ...],
        purchases: Iterable[tuple[str, PurchaseToInject]],
    ) -> EntityLoad:
        """Chargement de l'entité de `buyer` : ses fournisseurs et ses achats parmi ceux du
        groupe (`purchases` : entité, achat), ses UO étant celles de ses commandes."""
        own = tuple(p for entity, p in purchases if entity == buyer.entity)
        return cls(
            entity=buyer.entity,
            country=buyer.country,
            suppliers=tuple(s for s in suppliers if s.entity == buyer.entity),
            products=products,
            org_units=tuple(sorted({p.org_unit for p in own})),
            purchases=own,
        )


@dataclass
class InjectionReport:
    """Objets créés et objets déjà présents (rejeu) dans l'ERP d'une entité, tenus à jour
    par l'adaptateur pendant l'injection."""

    entity: str
    erp: str
    created: dict[Injected, int] = field(default_factory=dict)
    existing: dict[Injected, int] = field(default_factory=dict)

    def count(self, kind: Injected, *, new: bool) -> None:
        target = self.created if new else self.existing
        target[kind] = target.get(kind, 0) + 1

    @property
    def total_created(self) -> int:
        return sum(self.created.values())


def entity_loads(dataset: DemoDataset) -> tuple[EntityLoad, ...]:
    """Un chargement par entité acheteuse, dans l'ordre des entités. Le catalogue produits est
    commun au groupe : chaque ERP le reçoit en entier. Complexité : O(achats · lignes)."""
    purchases = [(p.order.entity, _purchase(p)) for p in dataset.purchases]
    return tuple(
        EntityLoad.of(buyer, dataset.suppliers, dataset.products, purchases)
        for buyer in dataset.buyers
    )


def _purchase(purchase: Purchase) -> PurchaseToInject:
    order, receipt = purchase.order, purchase.receipt
    return PurchaseToInject(
        order_number=order.number,
        order_date=order.issue_date,
        supplier=order.seller.id,
        org_unit=order.org_unit,
        lines=tuple(OrderLine(line.sku, line.quantity, line.unit_price) for line in order.lines),
        receipt_number=receipt.number,
        receipt_date=receipt.receipt_date,
        received=tuple(ReceivedLine(line.sku, line.received) for line in receipt.lines),
    )
