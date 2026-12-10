"""Reprise après un vrai redémarrage : lancement et décision dans deux processus distincts."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.contract

DEMO_PACK = Path(__file__).resolve().parents[2] / "packs" / "exemple-groupe"
MORPHIC = Path(sys.executable).parent / "morphic"


def _morphic(*args: str, actor: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "MORPHIC_ACTOR": actor, "OTEL_SDK_DISABLED": "true"}
    env.pop("MORPHIC_DATABASE_URL", None)
    database = os.environ.get("MORPHIC_TEST_DATABASE_URL")
    if database:
        env["MORPHIC_DATABASE_URL"] = database
    return subprocess.run(  # noqa: S603 (binaire du projet, arguments maîtrisés)
        [str(MORPHIC), "workflow", *args],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


def test_decision_in_a_new_process_resumes_the_paused_run(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, pack, ignore=shutil.ignore_patterns(".morphic"))

    started = _morphic(
        "start",
        str(pack),
        "approbation_depense",
        "--uo",
        "exemple-deutschland/bu-equipements",
        "--entree",
        "reference=R-42",
        "--entree",
        "montant=3000",
        actor="local:comptable",
    )
    assert started.returncode == 0, started.stderr
    run_id = re.search(r"approbation_depense-[0-9a-f]{32}", started.stdout)
    assert run_id is not None

    decided = _morphic(
        "decide",
        str(pack),
        run_id.group(0),
        "--uo",
        "exemple-deutschland",
        "--decision",
        "approuve",
        actor="local:daf-allemagne",
    )

    assert decided.returncode == 0, decided.stderr
    assert "terminé, décision approuve" in decided.stdout
    verified = subprocess.run(  # noqa: S603 (idem)
        [str(MORPHIC), "audit", "verify", str(pack)], capture_output=True, text=True, check=False
    )
    assert verified.returncode == 0, verified.stdout
