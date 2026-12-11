"""Cas d'usage d'injection avec de faux adaptateurs : chaque entité va dans son ERP."""

from __future__ import annotations

from pathlib import Path

import pytest

from intendant.demo.application.inject import ErpInjectionError, InjectDemoGroup
from intendant.demo.domain.defect_rates import CATALOG
from intendant.demo.domain.generator import generate
from intendant.demo.domain.injection import EntityLoad, Injected, InjectionReport, entity_loads
from intendant.demo.domain.profiles import profile
from tests.fakes.erp import InMemoryErp

pytestmark = pytest.mark.unit

LOADS = entity_loads(generate(profile("eti-standard"), 42, CATALOG))


class FakeReader:
    def __init__(self, loads: tuple[EntityLoad, ...]) -> None:
        self.loads = loads
        self.folders: list[Path] = []

    def read(self, folder: Path) -> tuple[EntityLoad, ...]:
        self.folders.append(folder)
        return self.loads


class BrokenErp:
    name = "en panne"

    def inject(self, load: EntityLoad) -> InjectionReport:
        raise ErpInjectionError(f"{self.name} injoignable pour {load.entity}")


def test_each_entity_is_injected_into_its_own_erp() -> None:
    odoo, erpnext = InMemoryErp("odoo"), InMemoryErp("erpnext")
    reader = FakeReader(LOADS)

    result = InjectDemoGroup(
        reader, {"exemple-france": odoo, "exemple-deutschland": erpnext}
    ).execute(Path("demo"))

    assert reader.folders == [Path("demo")]
    assert set(odoo.orders) == {p.order_number for p in LOADS[0].purchases}
    assert set(erpnext.orders) == {p.order_number for p in LOADS[1].purchases}
    assert [r.erp for r in result.reports] == ["odoo", "erpnext"]
    assert result.skipped == ()


def test_an_entity_without_erp_is_skipped_and_reported() -> None:
    odoo = InMemoryErp("odoo")

    result = InjectDemoGroup(FakeReader(LOADS), {"exemple-france": odoo}).execute(Path("demo"))

    assert [r.entity for r in result.reports] == ["exemple-france"]
    assert result.skipped == ("exemple-deutschland",)


def test_injecting_twice_creates_nothing_the_second_time() -> None:
    odoo = InMemoryErp("odoo")
    use_case = InjectDemoGroup(FakeReader(LOADS[:1]), {"exemple-france": odoo})

    first = use_case.execute(Path("demo"))
    second = use_case.execute(Path("demo"))

    assert first.reports[0].created[Injected.ORDERS] == len(LOADS[0].purchases)
    assert second.reports[0].total_created == 0
    assert second.reports[0].existing == first.reports[0].created


def test_an_unreachable_erp_stops_the_injection_with_its_reason() -> None:
    use_case = InjectDemoGroup(FakeReader(LOADS), {"exemple-france": BrokenErp()})

    with pytest.raises(ErpInjectionError, match="injoignable"):
        use_case.execute(Path("demo"))


def test_without_erp_variables_every_entity_is_skipped(tmp_path: Path) -> None:
    from intendant.bootstrap.services import build_demo_injector  # noqa: PLC0415 - câblage réel
    from intendant.demo.domain.defect_rates import CATALOG as RATES  # noqa: PLC0415
    from intendant.demo.infrastructure.files import JsonFilesDatasetWriter  # noqa: PLC0415

    JsonFilesDatasetWriter().write(generate(profile("eti-standard"), 42, RATES), (), tmp_path)

    result = build_demo_injector({}).execute(tmp_path)

    assert result.reports == ()
    assert result.skipped == ("exemple-france", "exemple-deutschland")
