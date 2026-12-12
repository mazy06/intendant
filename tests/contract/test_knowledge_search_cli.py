import json
import os
import shutil
from pathlib import Path
from typing import Any

import psycopg
import pytest
from typer.testing import CliRunner

from intendant.bootstrap.cli import app
from intendant.connaissances.infrastructure.pgvector_index import PgvectorIndex
from intendant.connaissances.infrastructure.sqlite_catalog import SqliteCatalog

pytestmark = pytest.mark.contract
DSN = os.getenv("INTENDANT_TEST_KNOWLEDGE_DATABASE_URL")
MODEL = os.getenv("INTENDANT_TEST_KNOWLEDGE_MODEL")
DEMO_PACK = Path(__file__).resolve().parents[2] / "packs/exemple-groupe"


def _write_source(path: Path) -> None:
    path.mkdir()
    rows = []
    for key, unit, group, paragraph in (
        ("fr", "exemple-france/bu-equipements", "GRP-FR-EQUIPEMENTS", "Badge de remplacement."),
        (
            "de",
            "exemple-deutschland/bu-equipements",
            "GRP-DE-EQUIPEMENTS",
            "Ersatzausweis abholen.",
        ),
    ):
        (path / f"{key}.md").write_text(paragraph)
        rows.append(
            {
                "id": key,
                "fichier": f"{key}.md",
                "titre": key,
                "langue": key,
                "uo": unit,
                "groupes_lecteurs": [group],
            }
        )
    (path / "index.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))


def _command(
    command: str,
    pack: Path,
    folder: Path,
    dsn: str,
    *options: str,
    status: int = 0,
) -> dict[str, Any]:
    scim = pack / "annuaire-demo"
    result = CliRunner().invoke(
        app,
        [
            "connaissances",
            command,
            str(pack),
            "--dossier",
            str(folder),
            "--scim",
            str(scim),
            *options,
        ],
        env={
            "INTENDANT_DATABASE_URL": dsn,
            "INTENDANT_ACTOR": "local:tester",
            "OTEL_SDK_DISABLED": "true",
        },
    )
    assert result.exit_code == status, (result.output, result.exception)
    return json.loads(result.stdout)


@pytest.mark.skipif(not DSN or not MODEL, reason="pgvector et modèle local requis")
def test_cli_applies_a_revocation_without_reindexing(tmp_path: Path) -> None:
    assert DSN
    assert MODEL
    with psycopg.connect(DSN) as db:
        db.execute("CREATE EXTENSION IF NOT EXISTS vector")
    pack = shutil.copytree(
        DEMO_PACK, tmp_path / "pack", ignore=shutil.ignore_patterns(".intendant")
    )
    folder = tmp_path / "connaissances"
    _write_source(folder)
    assert _command("synchroniser", pack, folder, DSN)["ajouts"] == ["de", "fr"]
    assert _command("indexer", pack, folder, DSN, "--modele", MODEL)["passages"] == 2

    def search() -> dict[str, Any]:
        return _command(
            "rechercher",
            pack,
            folder,
            DSN,
            "Comment obtenir un nouveau badge ?",
            "--modele",
            MODEL,
            "--lecteur",
            "u-002",
        )

    try:
        assert [hit["document"] for hit in search()["passages"]] == ["fr"]
        group_file = pack / "annuaire-demo/Groups.json"
        groups = json.loads(group_file.read_text())
        group = next(
            row for row in groups["Resources"] if row["displayName"] == "GRP-FR-EQUIPEMENTS"
        )
        group["members"] = []
        group_file.write_text(json.dumps(groups))
        assert search()["passages"] == []
    finally:
        with SqliteCatalog(pack / ".intendant/connaissances.sqlite").snapshot() as snapshot:
            PgvectorIndex(DSN).replace(snapshot.namespace, [])
