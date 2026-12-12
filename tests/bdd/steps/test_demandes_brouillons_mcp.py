"""Parcours S20 avec des jetons signés et le connecteur ERP de S19."""

import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when

from intendant.bootstrap.api import create_app
from intendant.bootstrap.services import build_pack_services, build_scim_source
from tests.bdd.steps import test_brouillons_erp as s19
from tests.bdd.steps import test_ingestion as ingestion
from tests.bdd.steps.test_mcp_documents import CLIENT, URL, rpc, tool
from tests.fakes.oidc import FakeProvider, fake_provider, oidc_env

pytestmark = pytest.mark.bdd
monde = ingestion.monde
erp = s19.erp
scenarios("demandes_brouillons_mcp.feature")
USER = "admin@intendant.test"
SCOPE = "documents:read documents:draft"


@pytest.fixture
def provider() -> Iterator[FakeProvider]:
    with fake_provider() as oidc:
        yield oidc


@pytest.fixture
def env(monde: ingestion.Monde, provider: FakeProvider, erp: s19.ERP) -> dict[str, str]:
    return {
        **os.environ,
        **oidc_env(provider),
        "INTENDANT_PACK_DIR": str(monde.pack_dir),
        "OTEL_SDK_DISABLED": "true",
        "INTENDANT_MCP_URL": URL,
        "INTENDANT_MCP_CLIENTS": CLIENT,
        "INTENDANT_MCP_DRAFT_CLIENTS": CLIENT,
    }


@pytest.fixture
def api(monde: ingestion.Monde, env: dict[str, str]) -> Iterator[TestClient]:
    build_pack_services(monde.pack_dir, env).import_directory.execute(
        build_scim_source(monde.pack_dir / "annuaire-demo")
    )
    with TestClient(create_app(env), base_url="http://localhost:8000") as client:
        yield client


def _web(provider: FakeProvider, roles: list[str] | None = None) -> dict[str, str]:
    return {"Authorization": "Bearer " + provider.token(USER, intendant_roles=roles or [])}


def _mcp(provider: FakeProvider, scope: str = SCOPE) -> str:
    return provider.token(USER, azp=CLIENT, aud=URL, scope=scope, intendant_roles=["comptable"])


@given(
    parsers.parse('une facture approuvée avec la politique de brouillon MCP "{mode}" dans "{unit}"')
)
def approved(  # noqa: PLR0913, PLR0917 (paramètres et fixtures du scénario)
    monde: ingestion.Monde,
    tmp_path: Path,
    erp: s19.ERP,
    provider: FakeProvider,
    mode: str,
    unit: str,
) -> None:
    s19._received(monde, tmp_path, unit)
    overlay = (monde.pack_dir / "overlays" / unit).with_suffix(".yaml")
    s19._edit(overlay, "products.documents.mcp_draft_mode", mode)
    s19._edit(overlay, "products.documents.mcp_draft_role", "comptable")
    ingestion.releve(monde, unit)
    env = {**os.environ, **oidc_env(provider), "INTENDANT_PACK_DIR": str(monde.pack_dir)}
    build_pack_services(monde.pack_dir, env).import_directory.execute(
        build_scim_source(monde.pack_dir / "annuaire-demo")
    )
    with TestClient(create_app(env)) as client:
        response = client.post(
            f"/v1/validations/{s19._run_id(monde)}/decision",
            headers=_web(provider, ["comptable"]),
            json={"version": 1, "decision": "valider"},
        )
    assert response.status_code == 200, response.text
    assert not erp.created


@when("un comptable demande deux fois le brouillon par MCP", target_fixture="request_result")
def request(api: TestClient, provider: FakeProvider, monde: ingestion.Monde) -> dict[str, Any]:
    args = {"piece_id": s19._run_id(monde)}
    bearer = _mcp(provider)
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(tool, api, bearer, "demander_brouillon", **args)
        second = tool(api, bearer, "demander_brouillon", **args)
        first = pending.result()
    assert not first["isError"], first
    assert not second["isError"], second
    assert first["structuredContent"] == second["structuredContent"]
    return dict(first["structuredContent"])


@then(parsers.parse('le statut de la demande est "{status}"'))
def status_is(request_result: dict[str, Any], status: str) -> None:
    assert request_result["statut"] == status


@then(parsers.parse("le nombre d'écritures dans l'ERP est \"{count:d}\""))
def writes(erp: s19.ERP, count: int) -> None:
    assert len(erp.created) == count


@when("un comptable approuve la demande web si elle est en attente")
def approve(
    api: TestClient, provider: FakeProvider, monde: ingestion.Monde, request_result: dict[str, Any]
) -> None:
    if request_result["statut"] != "en_attente_validation":
        return
    visible = api.get(
        "/v1/pieces-recues",
        params={"piece_id": s19._run_id(monde)},
        headers=_web(provider, ["comptable"]),
    )
    assert visible.json()["pieces"][0]["demande_brouillon"] == request_result
    response = api.post(
        f"/v1/demandes-brouillon/{s19._run_id(monde)}/decision",
        headers=_web(provider, ["comptable"]),
        json={"version": request_result["version"], "decision": "approuver"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["statut"] == "brouillon_cree"


@then("le client sans scope de brouillon ne peut rien demander")
def refuses_scope(
    api: TestClient, provider: FakeProvider, monde: ingestion.Monde, erp: s19.ERP
) -> None:
    result = rpc(
        api,
        _mcp(provider, "documents:read"),
        "tools/call",
        {
            "name": "demander_brouillon",
            "arguments": {"piece_id": s19._run_id(monde)},
        },
    )
    assert result.json()["result"]["isError"]
    assert not erp.created


@then("un compte sans rôle et une version dépassée ne déclenchent aucun envoi")
def refuses_web(
    api: TestClient,
    provider: FakeProvider,
    monde: ingestion.Monde,
    erp: s19.ERP,
    request_result: dict[str, Any],
) -> None:
    url = f"/v1/demandes-brouillon/{s19._run_id(monde)}/decision"
    for roles, version, status in (
        ([], request_result["version"], 404),
        (["comptable"], request_result["version"] + 1, 409),
    ):
        result = api.post(
            url, headers=_web(provider, roles), json={"version": version, "decision": "approuver"}
        )
        assert result.status_code == status
    assert not erp.created


@when("l'ERP crée le brouillon mais ne répond plus")
def lost_reply(
    api: TestClient, provider: FakeProvider, monde: ingestion.Monde, erp: s19.ERP
) -> None:
    erp.failure = True
    result = tool(api, _mcp(provider), "demander_brouillon", piece_id=s19._run_id(monde))
    assert result["structuredContent"]["statut"] == "a_reprendre"


@then("une demande rejouée après redémarrage retrouve le brouillon existant")
def resume_request(
    env: dict[str, str], provider: FakeProvider, monde: ingestion.Monde, erp: s19.ERP
) -> None:
    erp.offline = False
    with TestClient(create_app(env), base_url="http://localhost:8000") as restarted:
        result = tool(restarted, _mcp(provider), "demander_brouillon", piece_id=s19._run_id(monde))
    assert result["structuredContent"]["statut"] == "brouillon_cree"


@then("un refus de la demande interdit toute émission")
def decline(
    api: TestClient, provider: FakeProvider, monde: ingestion.Monde, request_result: dict[str, Any]
) -> None:
    piece_id = s19._run_id(monde)
    response = api.post(
        f"/v1/demandes-brouillon/{piece_id}/decision",
        headers=_web(provider, ["comptable"]),
        json={"version": request_result["version"], "decision": "refuser"},
    )
    assert response.status_code == 200
    assert response.json()["statut"] == "refusee"
    result = tool(api, _mcp(provider), "demander_brouillon", piece_id=piece_id)
    assert result["structuredContent"]["statut"] == "refusee"


@then("la demande hors unité est indistinguable d'une pièce absente")
def outside_unit(api: TestClient, provider: FakeProvider, monde: ingestion.Monde) -> None:
    bearer = provider.token(
        "clara.weber@exemple-industries.test",
        azp=CLIENT,
        aud=URL,
        scope=SCOPE,
        intendant_roles=["comptable"],
    )
    inaccessible, missing = [
        tool(api, bearer, "demander_brouillon", piece_id=piece_id)
        for piece_id in (s19._run_id(monde), "document_recu-" + "0" * 32)
    ]
    assert inaccessible["isError"]
    assert inaccessible["content"] == missing["content"]


@given("une facture reçue en attente de validation")
def awaiting(monde: ingestion.Monde, tmp_path: Path, erp: s19.ERP) -> None:
    unit = "exemple-france/bu-services"
    s19._received(monde, tmp_path, unit)
    overlay = (monde.pack_dir / "overlays" / unit).with_suffix(".yaml")
    s19._edit(overlay, "products.documents.mcp_draft_mode", "direct")
    s19._edit(overlay, "products.documents.mcp_draft_role", "comptable")
    ingestion.releve(monde, unit)


@then("le comptable ne peut pas demander de brouillon")
def nonapproved(api: TestClient, provider: FakeProvider, monde: ingestion.Monde) -> None:
    result = tool(api, _mcp(provider), "demander_brouillon", piece_id=s19._run_id(monde))
    assert result["isError"]
    assert not (monde.pack_dir / ".intendant" / "draft-grants.sqlite").exists()
