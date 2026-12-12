import json
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

pytestmark = pytest.mark.unit
SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "rapport_qualite.py"
MODULES = ("test_extraction_injection", "test_mcp_documents", "test_configuration_effective")


def _run(
    path: Path, *, evaluation: dict[str, object] | None = None
) -> subprocess.CompletedProcess[str]:
    args = [sys.executable, str(SCRIPT), "--securite", str(path)]
    if evaluation is not None:
        report = path.with_suffix(".json")
        report.write_text(json.dumps(evaluation), encoding="utf-8")
        args += ["--evaluation", str(report)]
    return subprocess.run(  # noqa: S603 (scripts de test locaux et arguments sans shell)
        args, check=False, capture_output=True, text=True
    )


def _suite(path: Path, modules: tuple[str, ...], outcome: str = "") -> None:
    root = ElementTree.Element("testsuites")
    suite = ElementTree.SubElement(root, "testsuite")
    for module in modules:
        case = ElementTree.SubElement(suite, "testcase", classname=f"tests.{module}")
        if outcome:
            ElementTree.SubElement(case, outcome).text = "contenu à ne pas publier"
    ElementTree.ElementTree(root).write(path)


def test_publishes_scores_and_security_in_one_summary(tmp_path: Path) -> None:
    path = tmp_path / "security.xml"
    _suite(path, MODULES)
    result = _run(
        path,
        evaluation={"scores": [{"groupe": "global", "reussis": 13, "total": 13}], "violations": []},
    )
    assert result.returncode == 0, result.stderr
    assert "3 / 3" in result.stdout
    assert "13 / 13" in result.stdout


@pytest.mark.parametrize("outcome", ["skipped", "failure", "error"])
def test_any_unverified_case_blocks_and_logs_only_counts(tmp_path: Path, outcome: str) -> None:
    path = tmp_path / "security.xml"
    _suite(path, MODULES, outcome)
    result = _run(path)
    assert result.returncode == 1
    assert "0 / 3" in result.stdout
    assert "contenu à ne pas publier" not in result.stdout


@pytest.mark.parametrize("modules", [(), ("test_extraction_injection",)])
def test_empty_suite_or_missing_category_blocks(tmp_path: Path, modules: tuple[str, ...]) -> None:
    path = tmp_path / "security.xml"
    _suite(path, modules)
    assert _run(path).returncode == 1


def test_a_failed_evaluation_also_blocks_the_combined_summary(tmp_path: Path) -> None:
    path = tmp_path / "security.xml"
    _suite(path, MODULES)
    result = _run(
        path,
        evaluation={
            "scores": [{"groupe": "global", "reussis": 12, "total": 13}],
            "violations": [{"groupe": "global", "motif": "regression"}],
        },
    )
    assert result.returncode == 1
    assert "12 / 13" in result.stdout
