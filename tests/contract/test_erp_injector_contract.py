"""Suite de contrat du port `ErpInjector` : l'ERP en mémoire, Odoo et ERPNext la passent.

Odoo n'est testé que si `INTENDANT_TEST_ODOO_URL`, `INTENDANT_TEST_ODOO_DATABASE` et
`INTENDANT_TEST_ODOO_API_KEY` sont définis (profil `erp` du compose, compte d'injection) :
    set -a; . odoo-injection.env; set +a
    INTENDANT_TEST_ODOO_URL=$INTENDANT_ODOO_URL ... pytest tests/contract -k erp
ERPNext de même avec `INTENDANT_TEST_ERPNEXT_URL`, `_API_KEY` et `_API_SECRET`
(fichier `erpnext-injection.env`).
Les clés métier portent un préfixe propre à chaque exécution : la suite n'entre pas en
collision avec le groupe de démonstration déjà injecté ni avec une exécution précédente.
"""

from __future__ import annotations

import os
import secrets
from collections.abc import Iterator
from dataclasses import replace

import pytest

from intendant.demo.application.inject import ErpInjectionError
from intendant.demo.application.ports import ErpInjector
from intendant.demo.domain.defect_rates import CATALOG
from intendant.demo.domain.generator import generate
from intendant.demo.domain.injection import EntityLoad, Injected, entity_loads
from intendant.demo.domain.profiles import profile
from intendant.demo.infrastructure.erpnext import ErpNextClient, ErpNextInjector
from intendant.demo.infrastructure.odoo import OdooClient, OdooInjector
from tests.fakes.erp import InMemoryErp
from tests.fakes.erp_clients import FakeErpNextClient, FakeOdooClient

pytestmark = pytest.mark.contract

ODOO = {
    name: os.environ.get(f"INTENDANT_TEST_ODOO_{name}") for name in ("URL", "DATABASE", "API_KEY")
}
odoo_only = pytest.mark.skipif(
    not all(ODOO.values()), reason="INTENDANT_TEST_ODOO_* absents : Odoo du profil erp requis"
)

ERPNEXT = {
    name: os.environ.get(f"INTENDANT_TEST_ERPNEXT_{name}")
    for name in ("URL", "API_KEY", "API_SECRET")
}
erpnext_only = pytest.mark.skipif(
    not all(ERPNEXT.values()),
    reason="INTENDANT_TEST_ERPNEXT_* absents : ERPNext du profil erp requis",
)


def _erpnext(url: str = "", *, wrong_secret: bool = False, timeout: float = 60) -> ErpNextInjector:
    return ErpNextInjector(
        ErpNextClient(
            url or ERPNEXT["URL"] or "",
            ERPNEXT["API_KEY"] or "",
            secrets.token_hex(8) if wrong_secret else ERPNEXT["API_SECRET"] or "",
            timeout,
        )
    )


def _small_load() -> EntityLoad:
    """Cinq achats de la petite PME, clés préfixées pour cette exécution."""
    tag = f"T{secrets.token_hex(3).upper()}-"
    [load] = entity_loads(generate(profile("petite-pme"), 3, CATALOG))
    purchases = load.purchases[:5]
    used = {line.sku for p in purchases for line in p.lines}
    return EntityLoad(
        entity=load.entity,
        country=load.country,
        suppliers=tuple(
            replace(s, id=tag + s.id)
            for s in load.suppliers
            if s.id in {p.supplier for p in purchases}
        ),
        products=tuple(replace(p, sku=tag + p.sku) for p in load.products if p.sku in used),
        org_units=tuple(tag + u for u in sorted({p.org_unit for p in purchases})),
        purchases=tuple(
            replace(
                p,
                order_number=tag + p.order_number,
                receipt_number=tag + p.receipt_number,
                supplier=tag + p.supplier,
                org_unit=tag + p.org_unit,
                lines=tuple(replace(line, sku=tag + line.sku) for line in p.lines),
                received=tuple(replace(r, sku=tag + r.sku) for r in p.received),
            )
            for p in purchases
        ),
    )


@pytest.fixture(
    params=[
        "memoire",
        "odoo-simule",
        "erpnext-simule",
        pytest.param("odoo", marks=odoo_only),
        pytest.param("erpnext", marks=erpnext_only),
    ]
)
def erp(request: pytest.FixtureRequest) -> Iterator[ErpInjector]:
    if request.param == "memoire":
        yield InMemoryErp()
    elif request.param == "odoo-simule":
        yield OdooInjector(FakeOdooClient())
    elif request.param == "erpnext-simule":
        yield ErpNextInjector(FakeErpNextClient())
    elif request.param == "erpnext":
        yield _erpnext()
    else:
        yield OdooInjector(
            OdooClient(ODOO["URL"] or "", ODOO["DATABASE"] or "", ODOO["API_KEY"] or "")
        )


def test_a_first_injection_creates_every_object_of_the_load(erp: ErpInjector) -> None:
    load = _small_load()

    report = erp.inject(load)

    assert report.entity == load.entity
    assert report.created == {
        Injected.SUPPLIERS: len(load.suppliers),
        Injected.PRODUCTS: len(load.products),
        Injected.ORG_UNITS: len(load.org_units),
        Injected.ORDERS: len(load.purchases),
        Injected.RECEIPTS: len(load.purchases),
    }
    assert report.existing == {}


def test_a_replay_creates_nothing_and_finds_everything(erp: ErpInjector) -> None:
    load = _small_load()
    first = erp.inject(load)

    second = erp.inject(load)

    assert second.total_created == 0
    assert second.existing == first.created


def test_a_replay_after_an_interruption_completes_the_load(erp: ErpInjector) -> None:
    load = _small_load()
    erp.inject(replace(load, purchases=load.purchases[:2]))

    report = erp.inject(load)

    assert report.created[Injected.ORDERS] == len(load.purchases) - 2
    assert report.existing[Injected.ORDERS] == 2
    assert Injected.SUPPLIERS not in report.created or report.created[Injected.SUPPLIERS] == 0


@odoo_only
def test_odoo_out_of_reach_is_reported_as_an_injection_error() -> None:
    unreachable = OdooInjector(OdooClient("http://127.0.0.1:9", "base", "cle", timeout=2))

    with pytest.raises(ErpInjectionError, match="injoignable"):
        unreachable.inject(_small_load())


@odoo_only
def test_odoo_refuses_a_wrong_api_key() -> None:
    wrong = OdooInjector(OdooClient(ODOO["URL"] or "", ODOO["DATABASE"] or "", "cle-invalide"))

    with pytest.raises(ErpInjectionError, match="refusé"):
        wrong.inject(_small_load())


@erpnext_only
def test_erpnext_out_of_reach_is_reported_as_an_injection_error() -> None:
    with pytest.raises(ErpInjectionError, match="injoignable"):
        _erpnext(url="http://127.0.0.1:9", timeout=2).inject(_small_load())


@erpnext_only
def test_erpnext_refuses_a_wrong_api_secret() -> None:
    with pytest.raises(ErpInjectionError, match="refusé"):
        _erpnext(wrong_secret=True).inject(_small_load())
