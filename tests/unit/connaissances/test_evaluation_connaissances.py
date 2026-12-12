import json
from pathlib import Path

import pytest
from scripts.evaluer_connaissances import REFERENCE, evaluate


def test_gate_detects_a_passage_shared_outside_its_unit(tmp_path: Path) -> None:
    reference = json.loads(REFERENCE.read_text())
    reference["badge-de"]["rang"].insert(0, ["fr-badge", 0.01])
    broken = tmp_path / "classement.json"
    broken.write_text(json.dumps(reference))
    report = evaluate(broken)
    assert "badge-de:isolation" in report["echecs"]


def test_gate_detects_a_translation_that_changes_the_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "scripts.evaluer_connaissances._translation",
        lambda _unit, _language, _excerpt: "Le badge est remis dans un délai de quatre jours.",
    )
    report = evaluate(REFERENCE)
    assert "badge-de:fidelite" in report["echecs"]
