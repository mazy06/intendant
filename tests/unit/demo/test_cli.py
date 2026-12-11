"""Options de défauts de `intendant demo generate`."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from intendant.bootstrap.cli import app

pytestmark = pytest.mark.unit


def test_defect_file_and_no_defects_are_mutually_exclusive(tmp_path: Path) -> None:
    rates = tmp_path / "defauts.json"
    rates.write_text('{"scan": 10}', encoding="utf-8")
    arguments = ["demo", "generate", "--out", str(tmp_path / "sortie")]

    result = CliRunner().invoke(app, [*arguments, "--defauts", str(rates), "--sans-defauts"])

    assert result.exit_code == 2
    assert "s'excluent" in result.output
    assert not (tmp_path / "sortie").exists()
