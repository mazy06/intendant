"""Étapes des scénarios « API de la plateforme » (S7)."""

from __future__ import annotations

import json
import shutil
from collections.abc import Iterator
from contextlib import ExitStack
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when

from morphic.bootstrap.api import create_app
from tests.fakes.tcp import line_server

pytestmark = pytest.mark.bdd

ROOT = Path(__file__).resolve().parents[3]
DEMO_PACK = ROOT / "packs" / "exemple-groupe"
UNREACHABLE_REDIS = "redis://127.0.0.1:9"

scenarios("api.feature")


class Monde:
    def __init__(self, stack: ExitStack) -> None:
        self.stack = stack
        self.env: dict[str, str] = {"OTEL_SDK_DISABLED": "true"}
        self.response: httpx.Response | None = None

    def get(self, url: str, **params: str) -> None:
        client = self.stack.enter_context(TestClient(create_app(self.env)))
        self.response = client.get(url, params=params)

    @property
    def body(self) -> Any:
        assert self.response is not None
        return self.response.json()

    def parameter(self, path: str) -> dict[str, Any]:
        return next(p for p in self.body["parametres"] if p["chemin"] == path)


@pytest.fixture
def monde() -> Iterator[Monde]:
    with ExitStack() as stack:
        yield Monde(stack)


@given("l'API servant le pack du groupe Exemple Industries")
def api(monde: Monde, tmp_path: Path) -> None:
    pack = tmp_path / "exemple-groupe"
    shutil.copytree(DEMO_PACK, pack, ignore=shutil.ignore_patterns(".morphic"))
    monde.env["MORPHIC_PACK_DIR"] = str(pack)


@given("un Redis joignable")
def redis_ok(monde: Monde) -> None:
    port = monde.stack.enter_context(line_server(b"+PONG\r\n"))
    monde.env["MORPHIC_REDIS_URL"] = f"redis://127.0.0.1:{port}"


@given("un Redis injoignable")
def redis_ko(monde: Monde) -> None:
    monde.env["MORPHIC_REDIS_URL"] = UNREACHABLE_REDIS


@when(parsers.parse('on demande "{url}"'))
def demander(monde: Monde, url: str) -> None:
    monde.get(url)


@when(parsers.parse('on demande la configuration effective de "{uo}"'))
def configuration(monde: Monde, uo: str) -> None:
    monde.get("/v1/configuration-effective", uo=uo)


@then(parsers.parse("la réponse a le code {code:d}"))
def code(monde: Monde, code: int) -> None:
    assert monde.response is not None
    assert monde.response.status_code == code, monde.response.text


@then(parsers.parse('le statut est "{statut}"'))
def statut(monde: Monde, statut: str) -> None:
    assert monde.body["statut"] == statut


@then(parsers.parse('la dépendance "{nom}" est "{statut}"'))
def dependance(monde: Monde, nom: str, statut: str) -> None:
    assert {"nom": nom, "statut": statut} in monde.body["dependances"]


@then("la réponse ne contient pas l'adresse de Redis")
def sans_adresse(monde: Monde) -> None:
    assert monde.response is not None
    assert "127.0.0.1" not in monde.response.text


@then(parsers.parse('le paramètre "{chemin}" vaut {valeur:d} fixé par "{origine}"'))
def parametre(monde: Monde, chemin: str, valeur: int, origine: str) -> None:
    found = monde.parameter(chemin)
    assert (found["valeur"], found["origine"], found["secret"]) == (valeur, origine, False)


@then(parsers.parse('le paramètre "{chemin}" est un secret masqué'))
def secret(monde: Monde, chemin: str) -> None:
    assert monde.parameter(chemin) | {"origine": ""} == {
        "chemin": chemin,
        "valeur": "***",
        "origine": "",
        "secret": True,
    }


@then(parsers.parse('la réponse ne contient pas "{texte}"'))
def sans_texte(monde: Monde, texte: str) -> None:
    assert monde.response is not None
    assert texte not in monde.response.text


@then("le contrat est celui de docs/api/openapi.json")
def contrat(monde: Monde) -> None:
    published = json.loads((ROOT / "docs" / "api" / "openapi.json").read_text(encoding="utf-8"))
    assert monde.body == published, "contrat modifié : lancer `make openapi` et le versionner"


@then(parsers.parse('toutes les routes métier commencent par "{prefix}"'))
def routes(monde: Monde, prefix: str) -> None:
    business = [p for p in monde.body["paths"] if not p.startswith("/health")]
    assert business
    assert all(p.startswith(prefix) for p in business)
