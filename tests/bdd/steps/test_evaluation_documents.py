from __future__ import annotations

import json
import shutil
from collections import deque
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.request import Request

import pytest
from click.testing import Result
from pytest_bdd import given, scenarios, then, when
from typer.testing import CliRunner

from intendant.bootstrap.cli import app
from intendant.socle.llm.infrastructure import providers

pytestmark = pytest.mark.bdd
scenarios("evaluation_documents.feature")


@pytest.fixture
def pack(tmp_path: Path) -> Path:
    return shutil.copytree(
        Path(__file__).parents[3] / "packs/exemple-groupe",
        tmp_path / "exemple-groupe",
        ignore=shutil.ignore_patterns(".intendant", "depot"),
    )


@given("un montant attendu incorrect dans le corpus")
def incorrect(pack: Path) -> None:
    corpus = pack / "evaluations/documents/corpus.jsonl"
    cases = [json.loads(line) for line in corpus.read_text().splitlines()]
    cases[0]["attendus"]["champs.total_ttc"]["valeur"] = "900.00"
    corpus.write_text("".join(json.dumps(case, ensure_ascii=False) + "\n" for case in cases))


@when("je lance l'évaluation de référence des documents", target_fixture="execution")
def run(pack: Path, tmp_path: Path) -> tuple[Result, dict[str, Any]]:
    report = tmp_path / "rapport.json"
    result = CliRunner().invoke(
        app,
        ["eval", "run", "--pack", str(pack), "--produit", "documents", "--rapport", str(report)],
    )
    return result, json.loads(report.read_text()) if report.exists() else {}


@then("le rapport contient les scores français et allemands")
def report(execution: tuple[Result, dict[str, Any]]) -> None:
    _, data = execution
    assert {row["groupe"] for row in data["scores"]} == {
        "global",
        "langue:fr",
        "langue:de",
        "uo:exemple-france/bu-services",
        "uo:exemple-deutschland/bu-equipements",
    }
    assert data["mode"] == "rejeu"


@then("la porte de mise en production réussit")
def accepts(execution: tuple[Result, dict[str, Any]]) -> None:
    result, report = execution
    assert result.exit_code == 0, result.output
    assert report["violations"] == []


@then("la porte de mise en production échoue")
def rejects(execution: tuple[Result, dict[str, Any]]) -> None:
    result, report = execution
    assert result.exit_code == 1, result.output
    assert report["violations"]


@then("le rapport désigne le seuil et la régression en cause")
def explains(execution: tuple[Result, dict[str, Any]]) -> None:
    _, report = execution
    reasons = {v["motif"] for v in report["violations"] if v["groupe"] == "langue:fr"}
    assert reasons == {"seuil", "regression"}


@given("un fournisseur allemand compatible configuré", target_fixture="calls")
def provider(pack: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    corpus = (pack / "evaluations/documents/corpus.jsonl").read_text().splitlines()
    replies = deque(reply for case in map(json.loads, corpus) for reply in case["rejeu"])
    calls: list[str] = []

    def respond(request: Request, *, timeout: float) -> BytesIO:
        assert request.full_url == "http://127.0.0.1:8765/v1/chat/completions"
        assert timeout > 0
        body = json.loads(request.data or b"")
        calls.append(body["model"])
        return BytesIO(
            json.dumps(
                {
                    "choices": [{"message": {"content": json.dumps(replies.popleft())}}],
                    "usage": {"prompt_tokens": 200, "completion_tokens": 150},
                }
            ).encode()
        )

    monkeypatch.setenv("INTENDANT_LLM_LOCAL_DE_URL", "http://127.0.0.1:8765/v1")
    monkeypatch.delenv("INTENDANT_LLM_LOCAL_DE_KEY", raising=False)
    monkeypatch.setattr(providers, "urlopen", respond)
    return calls


@when("je lance l'évaluation réelle des documents", target_fixture="execution")
def run_real(pack: Path, tmp_path: Path) -> tuple[Result, dict[str, Any]]:
    report = tmp_path / "rapport-reel.json"
    result = CliRunner().invoke(
        app,
        [
            "eval",
            "run",
            "--pack",
            str(pack),
            "--produit",
            "documents",
            "--reel",
            "--rapport",
            str(report),
        ],
    )
    return result, json.loads(report.read_text()) if report.exists() else {}


@then("le rapport contient uniquement les appels autorisés et un lancement audité")
def live_report(execution: tuple[Result, dict[str, Any]], calls: list[str], pack: Path) -> None:
    result, report = execution
    assert result.exit_code == 0, result.output
    assert report["mode"] == "reel"
    assert calls == ["modele-heberge-en-allemagne"] * 4
    audit = (pack / ".intendant/audit.jsonl").read_text()
    assert "evaluation.documents.reelle" in audit
    assert "EVAL-DE" not in audit


@given("une réponse LLM manquante dans le corpus")
def incomplete(pack: Path) -> None:
    corpus = pack / "evaluations/documents/corpus.jsonl"
    cases = [json.loads(line) for line in corpus.read_text().splitlines()]
    cases[2]["rejeu"].pop()
    corpus.write_text("".join(json.dumps(case, ensure_ascii=False) + "\n" for case in cases))


@then("la commande signale un rejeu inexploitable")
def replay_failure(execution: tuple[Result, dict[str, Any]]) -> None:
    result, report = execution
    assert result.exit_code == 2, result.output
    assert "Appel LLM absent du rejeu" in result.output
    assert not report
