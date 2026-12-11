"""Adaptateur `PackApprovalPolicy` : plafond d'approbation lu dans la configuration effective."""

from __future__ import annotations

import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from intendant.bootstrap.services import build_pack_services
from intendant.organisation.infrastructure.approval_policy import PackApprovalPolicy
from intendant.socle.orchestration.public import PolicyUnavailableError

pytestmark = pytest.mark.contract

DEMO_PACK = Path(__file__).resolve().parents[2] / "packs" / "exemple-groupe"


@pytest.fixture
def pack(tmp_path: Path) -> Path:
    copy = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, copy, ignore=shutil.ignore_patterns(".intendant"))
    return copy


def _policy(pack: Path) -> PackApprovalPolicy:
    return PackApprovalPolicy(build_pack_services(pack, {"OTEL_SDK_DISABLED": "true"}).resolve)


@pytest.mark.parametrize(
    ("org_unit", "ceiling"),
    [
        ("exemple-france/bu-services", 5000),
        ("exemple-deutschland/bu-equipements", 2000),
        ("", 5000),
    ],
)
def test_ceiling_follows_the_effective_configuration(
    pack: Path, org_unit: str, ceiling: int
) -> None:
    assert _policy(pack).ceiling_for(org_unit) == Decimal(ceiling)


@pytest.mark.parametrize("org_unit", ["exemple-italia", "../etc"])
def test_unknown_or_invalid_unit_is_unavailable(pack: Path, org_unit: str) -> None:
    with pytest.raises(PolicyUnavailableError):
        _policy(pack).ceiling_for(org_unit)


def test_invalid_pack_blocks_the_workflow(pack: Path) -> None:
    file = pack / "overlays" / "exemple-deutschland" / "_entite.yaml"
    text = file.read_text(encoding="utf-8").replace(
        "max_auto_amount: 2000", "max_auto_amount: 9000"
    )
    file.write_text(text, encoding="utf-8")  # assouplit le plafond du groupe : refusé

    with pytest.raises(PolicyUnavailableError, match="pack invalide"):
        _policy(pack).ceiling_for("exemple-deutschland")
