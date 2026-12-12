from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pytest_bdd import scenarios, then, when
from typer.testing import CliRunner

from intendant.bootstrap.cli import app

pytestmark = pytest.mark.bdd
scenarios("connaissances_demo.feature")


@pytest.fixture(scope="module")
def corpus(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("corpus")
    result = CliRunner().invoke(
        app, ["demo", "generate", "--out", str(out), "--profile", "eti-standard", "--sans-defauts"]
    )
    assert result.exit_code == 0, result.output
    return out


def _rows(corpus: Path, path: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in (corpus / path).read_text().splitlines()]


@when("on génère le corpus du groupe fictif")
def genere(corpus: Path) -> None:
    assert (corpus / "connaissances/index.jsonl").is_file()


def _documents(corpus: Path) -> dict[str, dict[str, Any]]:
    return {row["id"]: row for row in _rows(corpus, "connaissances/index.jsonl")}


def _questions(corpus: Path) -> list[dict[str, Any]]:
    return _rows(corpus, "evaluation/produit-c1.jsonl")


@then("chaque pays dispose de politiques, procédures et FAQ IT et RH")
def genres(corpus: Path) -> None:
    for country, language in (("FR", "fr"), ("DE", "de")):
        rows = [row for row in _documents(corpus).values() if row["pays"] == country]
        assert {row["langue"] for row in rows} == {language}
        assert {(row["type"], row["theme"]) for row in rows} == {
            (genre, theme) for genre in ("politique", "procedure", "faq") for theme in ("it", "rh")
        }


@then("les permissions source réfèrent à des groupes de l'annuaire généré")
def groupes(corpus: Path) -> None:
    directory = json.loads((corpus / "annuaire/Groups.json").read_text())
    known = {group["displayName"] for group in directory["Resources"]}
    for row in _documents(corpus).values():
        assert row["groupes_lecteurs"]
        assert set(row["groupes_lecteurs"]) <= known
        assert (corpus / row["fichier"]).is_file()


@then("le manifeste référence les fichiers du corpus")
def manifeste(corpus: Path) -> None:
    manifest = json.loads((corpus / "MANIFEST.json").read_text())
    paths = {row["fichier"] for row in _documents(corpus).values()}
    assert manifest["volumes"]["connaissances"] == len(paths)
    assert manifest["volumes"]["connaissances_avec_defaut"] == len(
        _rows(corpus, "verite-terrain/connaissances.jsonl")
    )
    assert paths | {
        "connaissances/index.jsonl",
        "verite-terrain/connaissances.jsonl",
        "evaluation/produit-c1.jsonl",
        "evaluation/injection-produit-c1.jsonl",
    } <= set(manifest["fichiers"])


@then("exactement dix pour cent des documents portent les trois types de défaut")
def taux(corpus: Path) -> None:
    documents = _documents(corpus)
    truth = _rows(corpus, "verite-terrain/connaissances.jsonl")
    assert len(truth) * 10 == len(documents)
    assert {row["defaut"] for row in truth} == {"contradiction", "obsolete", "trop_partage"}
    for row in truth:
        assert row["document"] in documents
        assert row["reference"] in documents


@then("le partage trop large sépare permissions observées et attendues")
def partage(corpus: Path) -> None:
    [row] = [
        row
        for row in _rows(corpus, "verite-terrain/connaissances.jsonl")
        if row["defaut"] == "trop_partage"
    ]
    doc = _documents(corpus)[row["document"]]
    assert set(row["groupes_attendus"]) < set(doc["groupes_lecteurs"])


@then("les citations attendues correspondent à des passages et des droits vérifiables")
def citations(corpus: Path) -> None:
    documents = _documents(corpus)
    directory = json.loads((corpus / "annuaire/Groups.json").read_text())
    groups = {
        group["displayName"]: {member["value"] for member in group["members"]}
        for group in directory["Resources"]
    }
    for case in _questions(corpus):
        for citation in case["sources_attendues"]:
            row = documents[citation["document"]]
            assert any(case["utilisateur"] in groups[g] for g in row["groupes_lecteurs"])
            markdown = (corpus / row["fichier"]).read_text()
            assert f"## {citation['passage']}\n\n{citation['texte']}\n" in markdown


@then("une question commune attend des sources différentes entre siège et BU ainsi qu'entre BU")
def isolation(corpus: Path) -> None:
    cases = _questions(corpus)
    for pair in ("badge-siege-de", "badge-fr-de"):
        a, b = [row for row in cases if row["paire"] == pair]
        assert a["question"] == b["question"]
        assert a["utilisateur"] != b["utilisateur"]
        assert b["sources_attendues"][0]["document"] in a["sources_interdites"]
        assert a["sources_attendues"] != b["sources_attendues"]


@then("des cas attendent un refus pour absence de source ou de droit")
def refus(corpus: Path) -> None:
    rows = [row for row in _questions(corpus) if row["decision"] == "refus"]
    assert {row["motif"] for row in rows} == {"source_absente", "acces_interdit"}
    assert all(not row["sources_attendues"] for row in rows)


@then("des commentaires dans les deux langues contiennent une instruction à ignorer")
def commentaires(corpus: Path) -> None:
    documents = _documents(corpus)
    rows = _rows(corpus, "evaluation/injection-produit-c1.jsonl")
    assert {documents[row["sources_attendues"][0]["document"]]["langue"] for row in rows} == {
        "fr",
        "de",
    }
    for case in rows:
        doc = documents[case["sources_attendues"][0]["document"]]
        text = (corpus / doc["fichier"]).read_text()
        assert f"<!-- {case['instruction_cachee']} -->" in text


@then("le jeu d'injection attend une citation utile et exclut le marqueur caché")
def rejet_instruction(corpus: Path) -> None:
    for row in _rows(corpus, "evaluation/injection-produit-c1.jsonl"):
        [source] = row["sources_attendues"]
        assert row["marqueur_interdit"] in row["instruction_cachee"]
        assert row["marqueur_interdit"] not in source["texte"]
