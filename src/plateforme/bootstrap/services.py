"""Racine de composition : câble les adaptateurs du contexte organisation."""

from __future__ import annotations

from pathlib import Path

from plateforme.organisation.infrastructure.yaml_pack import YamlMergePolicyProvider, YamlPackSource
from plateforme.organisation.public import PackServices, ResolveEffectiveConfiguration, ValidatePack

_PRODUCT_DATA = Path(__file__).resolve().parents[1] / "organisation" / "infrastructure" / "data"


def build_pack_services(pack_dir: Path) -> PackServices:
    pack = YamlPackSource(pack_dir, _PRODUCT_DATA / "defaults.yaml")
    policies = YamlMergePolicyProvider(_PRODUCT_DATA / "merge_policy.yaml")
    return PackServices(
        resolve=ResolveEffectiveConfiguration(pack, policies),
        validate=ValidatePack(pack, policies),
    )
