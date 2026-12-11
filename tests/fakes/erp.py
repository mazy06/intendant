"""ERP en mémoire : référentiels et commandes indexés par leur clé métier, comme un vrai ERP."""

from __future__ import annotations

from intendant.demo.application.inject import ErpInjectionError
from intendant.demo.domain.injection import (
    EntityLoad,
    Injected,
    InjectionReport,
    PurchaseToInject,
    ReceivedLine,
)


class InMemoryErp:
    def __init__(self, name: str = "memoire") -> None:
        self._name = name
        self.suppliers: set[str] = set()
        self.products: set[str] = set()
        self.org_units: set[str] = set()
        self.orders: dict[str, PurchaseToInject] = {}
        self.receipts: dict[str, tuple[ReceivedLine, ...]] = {}

    @property
    def name(self) -> str:
        return self._name

    def inject(self, load: EntityLoad) -> InjectionReport:
        report = InjectionReport(load.entity, self._name)
        for kind, keys, store in (
            (Injected.SUPPLIERS, [s.id for s in load.suppliers], self.suppliers),
            (Injected.PRODUCTS, [p.sku for p in load.products], self.products),
            (Injected.ORG_UNITS, list(load.org_units), self.org_units),
        ):
            for key in keys:
                report.count(kind, new=key not in store)
                store.add(key)
        for purchase in load.purchases:
            self._check_references(purchase)
            report.count(Injected.ORDERS, new=purchase.order_number not in self.orders)
            self.orders.setdefault(purchase.order_number, purchase)
            report.count(Injected.RECEIPTS, new=purchase.order_number not in self.receipts)
            self.receipts.setdefault(purchase.order_number, purchase.received)
        return report

    def _check_references(self, purchase: PurchaseToInject) -> None:
        missing = {purchase.supplier} - self.suppliers
        missing |= {line.sku for line in purchase.lines} - self.products
        missing |= {purchase.org_unit} - self.org_units
        if missing:
            raise ErpInjectionError(f"{purchase.order_number} : références inconnues {missing}")
