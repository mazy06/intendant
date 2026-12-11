"""Suite de contrat du port PackSource : le faux et l'adaptateur YAML la passent tous deux."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

import pytest
import yaml

from intendant.organisation.application.ports import PackSource
from intendant.organisation.domain.directory import GroupMapping
from intendant.organisation.domain.org_unit import OrgUnitPath
from intendant.organisation.infrastructure.yaml_pack import YamlPackSource
from tests.fakes.pack import InMemoryPackSource, overlay_source

pytestmark = pytest.mark.contract

BASE = {"llm": {"default": "petit-modele"}}
GROUP = {"locale": {"language": "fr"}}
OVERLAYS: Mapping[str, Mapping[str, object] | None] = {
    "exemple-france": {"connectors": {"erp": {"type": "odoo"}}},
    "exemple-france/bu-services": {"budgets": {"llm_monthly_eur": 200}},
    "exemple-france/bu-equipements": {},
    "exemple-deutschland": None,  # dossier sans _entite.yaml
    "exemple-deutschland/bu-equipements": {"locale": {"language": "de"}},
}

MAPPINGS = (
    GroupMapping("GRP-FR-SERVICES", OrgUnitPath("exemple-france/bu-services")),
    GroupMapping("GRP-FR-COMPTA", OrgUnitPath("exemple-france/bu-services/comptabilite")),
)

PackFactory = Callable[[], PackSource]


def _write_yaml(path: Path, values: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(values, allow_unicode=True), encoding="utf-8")


def _yaml_pack(tmp_path: Path) -> PackSource:
    base_file = tmp_path / "defaults.yaml"
    _write_yaml(base_file, BASE)
    pack_dir = tmp_path / "pack"
    _write_yaml(pack_dir / "pack.yaml", {"directory": "directory.yaml", "defaults": GROUP})
    _write_yaml(
        pack_dir / "directory.yaml",
        {"mappings": [{"group": m.group, "org_unit": m.org_unit.value} for m in MAPPINGS]},
    )
    units = {OrgUnitPath(k) for k in OVERLAYS}
    for raw, values in OVERLAYS.items():
        unit = OrgUnitPath(raw)
        has_children = any(o.value.startswith(f"{raw}/") for o in units)
        (pack_dir / "overlays" / raw).parent.mkdir(parents=True, exist_ok=True)
        if has_children:
            (pack_dir / "overlays" / raw).mkdir(parents=True, exist_ok=True)
        if values is not None:
            _write_yaml(pack_dir / overlay_source(unit, has_children=has_children), values)
    return YamlPackSource(pack_dir, base_file)


@pytest.fixture(params=["memoire", "yaml"])
def pack(request: pytest.FixtureRequest, tmp_path: Path) -> PackSource:
    if request.param == "memoire":
        return InMemoryPackSource(BASE, GROUP, OVERLAYS, mappings=MAPPINGS)
    return _yaml_pack(tmp_path)


def test_base_layer_holds_product_defaults(pack: PackSource) -> None:
    assert pack.base_layer().values == BASE


def test_group_alone_for_the_root(pack: PackSource) -> None:
    layers = pack.layers_for(OrgUnitPath(""))

    assert [(layer.source, layer.values) for layer in layers] == [("pack.yaml", GROUP)]


def test_layers_go_from_group_to_leaf(pack: PackSource) -> None:
    layers = pack.layers_for(OrgUnitPath("exemple-france/bu-services"))

    assert [layer.source for layer in layers] == [
        "pack.yaml",
        "overlays/exemple-france/_entite.yaml",
        "overlays/exemple-france/bu-services.yaml",
    ]
    assert layers[-1].values == {"budgets": {"llm_monthly_eur": 200}}


def test_entity_without_file_contributes_no_layer(pack: PackSource) -> None:
    layers = pack.layers_for(OrgUnitPath("exemple-deutschland/bu-equipements"))

    assert [layer.source for layer in layers] == [
        "pack.yaml",
        "overlays/exemple-deutschland/bu-equipements.yaml",
    ]


def test_unit_without_any_file_inherits_the_layers_of_its_ancestors(pack: PackSource) -> None:
    """Une UO venue de l'annuaire, sans fichier, reçoit les couches de ses ancêtres."""
    layers = pack.layers_for(OrgUnitPath("exemple-france/bu-services/comptabilite"))

    assert [layer.source for layer in layers] == [
        "pack.yaml",
        "overlays/exemple-france/_entite.yaml",
        "overlays/exemple-france/bu-services.yaml",
    ]


def test_directory_mappings_are_read_in_order(pack: PackSource) -> None:
    assert tuple(pack.directory_mappings()) == MAPPINGS


def test_org_units_are_listed_in_order(pack: PackSource) -> None:
    assert [u.value for u in pack.org_units()] == sorted(OVERLAYS)


def test_files_start_with_the_pack_file_then_each_overlay_sorted(pack: PackSource) -> None:
    files = pack.files()

    assert (files[0].source, files[0].kind) == ("pack.yaml", "pack")
    assert files[0].content["defaults"] == GROUP
    assert [(f.source, f.kind, f.content) for f in files[1:]] == [
        (
            "overlays/exemple-deutschland/bu-equipements.yaml",
            "overlay",
            {"locale": {"language": "de"}},
        ),
        (
            "overlays/exemple-france/_entite.yaml",
            "overlay",
            {"connectors": {"erp": {"type": "odoo"}}},
        ),
        ("overlays/exemple-france/bu-equipements.yaml", "overlay", {}),
        (
            "overlays/exemple-france/bu-services.yaml",
            "overlay",
            {"budgets": {"llm_monthly_eur": 200}},
        ),
    ]
