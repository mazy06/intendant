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

from intendant.bootstrap.api import create_app
from intendant.bootstrap.services import AUDIT_LOG, build_pack_services, build_scim_source
from intendant.socle.audit.infrastructure.jsonl_log import JsonlAuditLog
from intendant.socle.audit.public import AuditEvent
from tests.fakes.oidc import FakeProvider, fake_provider, oidc_env
from tests.fakes.tcp import line_server

pytestmark = pytest.mark.bdd

ROOT = Path(__file__).resolve().parents[3]
DEMO_PACK = ROOT / "packs" / "exemple-groupe"
UNREACHABLE_REDIS = "redis://127.0.0.1:9"

scenarios("api.feature", "acces_configuration.feature")


class Monde:
    def __init__(self, stack: ExitStack) -> None:
        self.stack = stack
        self.provider: FakeProvider = stack.enter_context(fake_provider())
        self.env: dict[str, str] = {"OTEL_SDK_DISABLED": "true", **oidc_env(self.provider)}
        self.response: httpx.Response | None = None
        self.headers: dict[str, str] = {}
        self.subject = "5d1c0a5e-0000-4000-8000-00000000b0b0"

    def get(self, url: str, **params: str) -> None:
        client = self.stack.enter_context(TestClient(create_app(self.env)))
        self.response = client.get(url, params=params, headers=self.headers)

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


@given("l'API servant le pack du groupe Exemple Industries, son annuaire importé")
def api(monde: Monde, tmp_path: Path) -> None:
    pack = tmp_path / "exemple-groupe"
    shutil.copytree(DEMO_PACK, pack, ignore=shutil.ignore_patterns(".intendant"))
    services = build_pack_services(
        pack, {"OTEL_SDK_DISABLED": "true", "INTENDANT_ACTOR": "local:test"}
    )
    services.import_directory.execute(build_scim_source(pack / "annuaire-demo"))
    monde.env["INTENDANT_PACK_DIR"] = str(pack)


@given(parsers.parse('l\'utilisateur "{email}" connecté'))
def connecte(monde: Monde, email: str) -> None:
    token = monde.provider.token(email, subject=monde.subject)
    monde.headers = {"Authorization": f"Bearer {token}"}


@when("on demande la liste des UO consultables")
def liste_uo(monde: Monde) -> None:
    monde.get("/v1/unites-organisationnelles")


@given("un Redis joignable")
def redis_ok(monde: Monde) -> None:
    port = monde.stack.enter_context(line_server(b"+PONG\r\n"))
    monde.env["INTENDANT_REDIS_URL"] = f"redis://127.0.0.1:{port}"


@given("un Redis injoignable")
def redis_ko(monde: Monde) -> None:
    monde.env["INTENDANT_REDIS_URL"] = UNREACHABLE_REDIS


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
    found = monde.parameter(chemin)
    assert (found["valeur"], found["secret"]) == ("***", True)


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


@then(parsers.parse('les UO consultables sont "{unites}"'))
def unites(monde: Monde, unites: str) -> None:
    expected = [u.strip() for u in unites.split(",") if u.strip()]
    assert monde.body == {"unites": expected}


@then("aucune UO n'est consultable")
def aucune(monde: Monde) -> None:
    assert monde.body == {"unites": []}


@then(
    parsers.parse(
        'le journal d\'audit contient le refus "{action}" pour "{uo}", attribué au sujet '
        "de l'utilisateur"
    )
)
def refus_audite(monde: Monde, action: str, uo: str) -> None:
    pack = Path(monde.env["INTENDANT_PACK_DIR"])
    events = [r for r in JsonlAuditLog(pack / AUDIT_LOG).records() if isinstance(r, AuditEvent)]
    refused = [(e.actor, e.org_unit, e.outcome) for e in events if e.action == action]
    assert refused == [(f"oidc:{monde.subject}", uo, "refuse")]


@then(parsers.parse('le paramètre "{chemin}" est verrouillé par "{fichier}"'))
def verrouille(monde: Monde, chemin: str, fichier: str) -> None:
    found = monde.parameter(chemin)
    assert (found["verrouille"], found["verrouille_par"]) == (True, fichier)


@then(parsers.parse('le paramètre "{chemin}" n\'est pas verrouillé'))
def non_verrouille(monde: Monde, chemin: str) -> None:
    found = monde.parameter(chemin)
    assert (found["verrouille"], found["verrouille_par"]) == (False, None)
