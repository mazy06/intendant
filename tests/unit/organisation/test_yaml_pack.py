"""Cas propres aux fichiers : pack absent, YAML illisible, forme inattendue, texte international."""

from __future__ import annotations

from pathlib import Path

import pytest

from plateforme.organisation.application.errors import PackUnreadableError
from plateforme.organisation.domain.configuration import MergeStrategy
from plateforme.organisation.domain.org_unit import OrgUnitPath
from plateforme.organisation.infrastructure.yaml_pack import YamlMergePolicyProvider, YamlPackSource

pytestmark = pytest.mark.unit


def _pack(tmp_path: Path, pack_yaml: str = "defaults: {}\n") -> YamlPackSource:
    (tmp_path / "defaults.yaml").write_text("{}\n", encoding="utf-8")
    (tmp_path / "pack").mkdir()
    (tmp_path / "pack" / "pack.yaml").write_text(pack_yaml, encoding="utf-8")
    return YamlPackSource(tmp_path / "pack", tmp_path / "defaults.yaml")


def test_missing_pack_file_is_reported_with_its_name(tmp_path: Path) -> None:
    source = YamlPackSource(tmp_path / "absent", tmp_path / "defaults.yaml")

    with pytest.raises(PackUnreadableError, match=r"pack\.yaml"):
        source.layers_for(OrgUnitPath(""))


def test_invalid_yaml_is_reported_with_the_file_name(tmp_path: Path) -> None:
    source = _pack(tmp_path)
    overlay = tmp_path / "pack" / "overlays" / "exemple-france.yaml"
    overlay.parent.mkdir()
    overlay.write_text("locale: [non fermé\n", encoding="utf-8")

    with pytest.raises(PackUnreadableError, match=r"overlays/exemple-france\.yaml"):
        source.layers_for(OrgUnitPath("exemple-france"))


def test_overlay_that_is_not_a_mapping_is_rejected(tmp_path: Path) -> None:
    source = _pack(tmp_path)
    overlay = tmp_path / "pack" / "overlays" / "exemple-france.yaml"
    overlay.parent.mkdir()
    overlay.write_text("- une\n- liste\n", encoding="utf-8")

    with pytest.raises(PackUnreadableError, match="dictionnaire"):
        source.layers_for(OrgUnitPath("exemple-france"))


def test_group_section_defaults_must_be_a_mapping(tmp_path: Path) -> None:
    with pytest.raises(PackUnreadableError, match="defaults"):
        _pack(tmp_path, "defaults: 12\n").layers_for(OrgUnitPath(""))


def test_empty_overlay_file_means_no_override(tmp_path: Path) -> None:
    source = _pack(tmp_path)
    overlay = tmp_path / "pack" / "overlays" / "exemple-france.yaml"
    overlay.parent.mkdir()
    overlay.write_text("# rien à surcharger\n", encoding="utf-8")

    assert source.layers_for(OrgUnitPath("exemple-france"))[-1].values == {}


def test_international_text_is_read_as_utf8(tmp_path: Path) -> None:
    source = _pack(tmp_path, "defaults:\n  signature: « Straße – Équipe »\n")  # noqa: RUF001 (tiret volontaire : texte réel de client)

    assert source.layers_for(OrgUnitPath(""))[0].values == {"signature": "« Straße – Équipe »"}  # noqa: RUF001 (tiret volontaire : texte réel de client)


def test_policy_file_maps_paths_to_strategies(tmp_path: Path) -> None:
    policy_file = tmp_path / "merge_policy.yaml"
    policy_file.write_text(
        "strategies:\n  products.documents.max_auto_amount: plafond\n", encoding="utf-8"
    )

    policy = YamlMergePolicyProvider(policy_file).load()

    assert policy.strategy_for("products.documents.max_auto_amount") is MergeStrategy.CEILING


def test_unknown_strategy_name_is_rejected(tmp_path: Path) -> None:
    policy_file = tmp_path / "merge_policy.yaml"
    policy_file.write_text("strategies:\n  budgets.x: au_feeling\n", encoding="utf-8")

    with pytest.raises(PackUnreadableError, match="au_feeling"):
        YamlMergePolicyProvider(policy_file).load()
