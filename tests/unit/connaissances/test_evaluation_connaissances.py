import gzip
import hashlib
import json
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from scripts.evaluer_connaissances import REFERENCE, IncompleteSampleError, evaluate, evaluate_mkqa


def test_gate_detects_a_passage_shared_outside_its_unit() -> None:
    reference = json.loads(REFERENCE.read_text())
    reference["badge-de"]["rang"].insert(0, ["fr-badge", 0.01])
    report = evaluate(reference)
    assert "badge-de:isolation" in report["echecs"]


def test_gate_detects_a_translation_that_changes_the_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "scripts.evaluer_connaissances._translation",
        lambda _unit, _language, _excerpt: "Le badge est remis dans un délai de quatre jours.",
    )
    report = evaluate(json.loads(REFERENCE.read_text()))
    assert "badge-de:fidelite" in report["echecs"]


def test_public_evaluation_reads_a_gzip_stream_and_checks_both_directions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = gzip.compress(
        b'{"queries":{"fr":"Badge","de":"Ausweis"}}\n'
        b'{"queries":{"fr":"","de":"leer"}}\n'
        b'{"queries":{"fr":"Conge","de":"Urlaub"}}\n'
    )

    def passages(texts: tuple[str, ...]) -> tuple[tuple[float, ...], ...]:
        assert texts in {("Badge", "Conge"), ("Ausweis", "Urlaub")}
        return ((1.0, 0.0), (0.0, 1.0))

    monkeypatch.setattr(
        "scripts.evaluer_connaissances.LocalEmbeddings",
        lambda _model: SimpleNamespace(passages=passages),
    )
    report = evaluate_mkqa(BytesIO(payload), Path("modele"), size=2)
    assert report["sha256"] == hashlib.sha256(payload).hexdigest()
    assert (report["fr_vers_de"], report["de_vers_fr"]) == (2, 2)
    with pytest.raises(IncompleteSampleError):
        evaluate_mkqa(BytesIO(payload), Path("modele"), size=3)
