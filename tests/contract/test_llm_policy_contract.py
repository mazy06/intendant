"""Adaptateur `PackLlmPolicy` : règles LLM lues dans la configuration effective du pack."""

from __future__ import annotations

import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from intendant.bootstrap.services import build_pack_services
from intendant.organisation.infrastructure.llm_policy import PackLlmPolicy
from intendant.socle.llm.public import PolicyUnavailableError

pytestmark = pytest.mark.contract

DEMO_PACK = Path(__file__).resolve().parents[2] / "packs" / "exemple-groupe"


@pytest.fixture
def pack(tmp_path: Path) -> Path:
    copy = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, copy, ignore=shutil.ignore_patterns(".intendant"))
    return copy


def _policy(pack: Path) -> PackLlmPolicy:
    return PackLlmPolicy(build_pack_services(pack, {"OTEL_SDK_DISABLED": "true"}).resolve)


def test_bu_policy_carries_the_budget_of_each_level(pack: Path) -> None:
    policy = _policy(pack).policy_for("exemple-france/bu-services")

    assert policy.default_model == "claude-sonnet-5-5"
    assert policy.sensitive_model is None
    assert policy.budgets == (
        ("", Decimal(1000)),
        ("exemple-france", Decimal(1000)),
        ("exemple-france/bu-services", Decimal(200)),
    )


def test_sensitive_model_is_inherited_from_the_entity(pack: Path) -> None:
    policy = _policy(pack).policy_for("exemple-deutschland/bu-equipements")

    assert policy.sensitive_model == "local/modele-heberge-en-allemagne"
    assert policy.budgets[1] == ("exemple-deutschland", Decimal(400))


def test_group_policy_has_a_single_level(pack: Path) -> None:
    assert _policy(pack).policy_for("").budgets == (("", Decimal(1000)),)


@pytest.mark.parametrize("org_unit", ["exemple-italia", "../etc"])
def test_unknown_or_invalid_unit_is_unavailable(pack: Path, org_unit: str) -> None:
    with pytest.raises(PolicyUnavailableError):
        _policy(pack).policy_for(org_unit)


def test_invalid_pack_blocks_every_call(pack: Path) -> None:
    file = pack / "overlays" / "exemple-france" / "bu-services.yaml"
    text = file.read_text(encoding="utf-8").replace("llm_monthly_eur: 200", "llm_monthly_eur: 5000")
    file.write_text(text, encoding="utf-8")  # au-dessus du budget de l'entité : refusé

    with pytest.raises(PolicyUnavailableError, match="pack invalide"):
        _policy(pack).policy_for("exemple-france/bu-services")
