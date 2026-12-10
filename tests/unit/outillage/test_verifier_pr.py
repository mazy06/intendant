"""Contrôle de la Definition of Done dans la description d'une pull request."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[3]
DOD_FILE = ROOT / ".github" / "definition-of-done.md"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "verifier_pr", ROOT / "scripts" / "verifier_pr.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["verifier_pr"] = module
    spec.loader.exec_module(module)
    return module


verifier = _load()
REFERENCE = verifier.dod_items(DOD_FILE.read_text(encoding="utf-8"))


def _body(*, closes: str = "Closes #3", overrides: dict[int, str] | None = None) -> str:
    lines = [f"- [x] {item}" for item in REFERENCE]
    for index, line in (overrides or {}).items():
        lines[index] = line
    return f"## Objectif\nTexte.\n\n{closes}\n\n## Definition of Done\n" + "\n".join(lines)


def test_reference_has_the_expected_items() -> None:
    assert len(REFERENCE) == 22
    assert any(item.startswith("make check passe") for item in REFERENCE)


def test_complete_dod_with_linked_story_is_accepted() -> None:
    assert verifier.check(_body(), REFERENCE) == []


def test_pull_request_without_linked_story_is_rejected() -> None:
    errors = verifier.check(_body(closes="Voir la story S2"), REFERENCE)

    assert errors == ["Aucune user story liée : ajouter « Closes #<numéro de l'issue> »."]


def test_unchecked_item_is_rejected_with_its_text() -> None:
    errors = verifier.check(_body(overrides={0: f"- [ ] {REFERENCE[0]}"}), REFERENCE)

    assert errors == [f"Point de la DoD non coché : {REFERENCE[0]}"]


def test_unchecked_item_justified_as_not_applicable_is_accepted() -> None:
    line = f"- [ ] {REFERENCE[18]} — N/A : aucun nouveau flux dans cette story"

    assert verifier.check(_body(overrides={18: line}), REFERENCE) == []


@pytest.mark.parametrize("suffix", [" — N/A", " — N/A :", " — N/A :   "])
def test_not_applicable_without_reason_is_rejected(suffix: str) -> None:
    line = f"- [ ] {REFERENCE[18]}{suffix}"

    errors = verifier.check(_body(overrides={18: line}), REFERENCE)

    assert errors == [f"Point de la DoD non coché : {REFERENCE[18]}"]


def test_removed_item_is_rejected() -> None:
    body = _body().replace(f"- [x] {REFERENCE[5]}\n", "")

    errors = verifier.check(body, REFERENCE)

    assert errors == [f"Point de la DoD absent de la description : {REFERENCE[5]}"]


def test_empty_description_lists_every_problem() -> None:
    errors = verifier.check("", REFERENCE)

    assert errors[0].startswith("Aucune user story liée")
    assert len(errors) == 1 + len(REFERENCE)


@pytest.mark.parametrize("keyword", ["closes", "Fixes", "RESOLVES"])
def test_github_closing_keywords_are_accepted(keyword: str) -> None:
    assert verifier.check(_body(closes=f"{keyword} #12"), REFERENCE) == []


@pytest.mark.parametrize(
    "template",
    [
        ROOT / ".github" / "pull_request_template.md",
        ROOT / ".github" / "ISSUE_TEMPLATE" / "user-story.md",
    ],
)
def test_templates_repeat_the_reference_dod_word_for_word(template: Path) -> None:
    assert verifier.dod_items(template.read_text(encoding="utf-8")) == REFERENCE


def test_main_reads_the_body_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("PR_BODY", _body(closes=""))

    code = verifier.main([str(DOD_FILE)])

    assert code == 1
    assert "Aucune user story liée" in capsys.readouterr().out
