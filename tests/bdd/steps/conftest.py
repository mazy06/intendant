"""Génération du groupe de démonstration partagée par les scénarios S10 et S11 : une seule
génération par profil et graine pour toute la session (le rendu des scans prend du temps)."""

from __future__ import annotations

import json
from functools import cached_property
from pathlib import Path
from typing import Any

import pytest
from pytest_bdd import given, parsers
from typer.testing import CliRunner

from intendant.bootstrap.cli import app

_GENERATIONS: dict[tuple[str, int], Path] = {}


class Groupe:
    """Sortie d'une génération, lue une seule fois pour tous les scénarios."""

    def __init__(self, dossier: Path) -> None:
        self.dossier = dossier

    def jsonl(self, relatif: str) -> list[dict[str, Any]]:
        lignes = (self.dossier / relatif).read_text(encoding="utf-8").splitlines()
        return [json.loads(ligne) for ligne in lignes]

    @cached_property
    def achats(self) -> list[dict[str, Any]]:
        return self.jsonl("transactions/achats.jsonl")

    @cached_property
    def documents(self) -> list[dict[str, Any]]:
        return self.jsonl("verite-terrain/documents.jsonl")

    @cached_property
    def evaluation(self) -> list[dict[str, Any]]:
        return self.jsonl("evaluation/produit-a.jsonl")

    @cached_property
    def propres(self) -> list[dict[str, Any]]:
        """Documents sans défaut volontaire."""
        return [d for d in self.documents if not d["defaut"]]

    def factures(self, *formats: str) -> list[dict[str, Any]]:
        return [d for d in self.documents if d["type"] != "commande" and d["format"] in formats]

    def avec_defaut(self, nom: str) -> list[dict[str, Any]]:
        return [d for d in self.documents if d["defaut"] and d["defaut"]["type"] == nom]


@pytest.fixture(scope="session")
def generations(tmp_path_factory: pytest.TempPathFactory) -> dict[tuple[str, int], Path]:
    _GENERATIONS.clear()
    _GENERATIONS[("racine", 0)] = tmp_path_factory.mktemp("documents-demo")
    return _GENERATIONS


@given(
    parsers.parse('le groupe "{profil}" généré avec la graine {graine:d}'),
    target_fixture="groupe",
)
def groupe_genere(generations: dict[tuple[str, int], Path], profil: str, graine: int) -> Groupe:
    if (profil, graine) not in generations:
        sortie = generations[("racine", 0)] / f"{profil}-{graine}"
        arguments = ["--profile", profil, "--seed", str(graine), "--out", str(sortie)]
        resultat = CliRunner().invoke(app, ["demo", "generate", *arguments])
        assert resultat.exit_code == 0, resultat.output
        generations[(profil, graine)] = sortie
    return Groupe(generations[(profil, graine)])
