"""Chargement d'un ERP par entité : ce que le groupe fictif injecte dans chaque ERP."""

from __future__ import annotations

import pytest

from intendant.demo.domain.defect_rates import CATALOG
from intendant.demo.domain.generator import generate
from intendant.demo.domain.injection import Injected, InjectionReport, entity_loads
from intendant.demo.domain.model import DemoDataset
from intendant.demo.domain.profiles import profile

pytestmark = pytest.mark.unit


@pytest.fixture(scope="module")
def dataset() -> DemoDataset:
    return generate(profile("eti-standard"), 42, CATALOG)


def test_one_load_per_entity_with_its_own_suppliers_and_purchases(dataset: DemoDataset) -> None:
    loads = {load.entity: load for load in entity_loads(dataset)}

    assert set(loads) == {"exemple-france", "exemple-deutschland"}
    for entity, load in loads.items():
        assert load.suppliers
        assert {s.entity for s in load.suppliers} == {entity}
        assert len(load.purchases) == sum(1 for p in dataset.purchases if p.order.entity == entity)
    assert loads["exemple-france"].country == "FR"
    assert loads["exemple-deutschland"].country == "DE"


def test_purchases_reference_only_injected_suppliers_products_and_org_units(
    dataset: DemoDataset,
) -> None:
    for load in entity_loads(dataset):
        suppliers = {s.id for s in load.suppliers}
        skus = {p.sku for p in load.products}
        for purchase in load.purchases:
            assert purchase.supplier in suppliers
            assert purchase.org_unit in load.org_units
            assert {line.sku for line in purchase.lines} <= skus
            assert {line.sku for line in purchase.received} <= skus


def test_received_quantities_are_those_of_the_goods_receipt(dataset: DemoDataset) -> None:
    by_number = {p.order.number: p for p in dataset.purchases}
    for load in entity_loads(dataset):
        for purchase in load.purchases:
            receipt = by_number[purchase.order_number].receipt
            assert purchase.receipt_number == receipt.number
            assert [(r.sku, r.received) for r in purchase.received] == [
                (r.sku, r.received) for r in receipt.lines
            ]


def test_report_counts_created_and_existing_objects_separately() -> None:
    report = InjectionReport("exemple-france", "odoo")

    report.count(Injected.SUPPLIERS, new=True)
    report.count(Injected.SUPPLIERS, new=True)
    report.count(Injected.ORDERS, new=False)

    assert report.created == {Injected.SUPPLIERS: 2}
    assert report.existing == {Injected.ORDERS: 1}
    assert report.total_created == 2
