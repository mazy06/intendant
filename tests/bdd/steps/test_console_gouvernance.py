"""Parcours S23 via l'API, le journal et les coûts persistés du pack."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, scenarios, then, when

from intendant.bootstrap.api import create_app
from intendant.bootstrap.ingestion import document_store
from intendant.bootstrap.services import (
    AUDIT_LOG,
    build_llm_gateway,
    build_pack_services,
    build_scim_source,
    build_workflow_services,
)
from intendant.documents.application.ingestion import WAIT_STEP
from intendant.documents.domain.ingestion import fingerprint, storage_key
from intendant.socle.audit.infrastructure.jsonl_log import JsonlAuditLog, SystemClock
from intendant.socle.audit.public import AuditRecorder
from intendant.socle.llm.application.gateway import CompletionPausedError
from intendant.socle.llm.public import CompletionRequest, LlmGateway, Prompt
from intendant.socle.orchestration.public import RunRequest, RunStatus
from tests.bdd.steps import test_ingestion as ingestion
from tests.fakes.llm import ScriptedProvider
from tests.fakes.oidc import FakeProvider, fake_provider, oidc_env

pytestmark = pytest.mark.bdd
scenarios("console_gouvernance.feature")
monde = ingestion.monde
FR = "exemple-france/bu-services"
DE = "exemple-deutschland/bu-equipements"
MONTH = "2026-03"
BASE = "/v1/gouvernance"


@pytest.fixture
def provider() -> Iterator[FakeProvider]:
    with fake_provider() as oidc:
        yield oidc


@pytest.fixture
def pack(monde: ingestion.Monde, tmp_path: Path) -> Path:
    ingestion.pack_du_groupe(monde, tmp_path)
    return monde.pack_dir


@pytest.fixture
def client(pack: Path, provider: FakeProvider) -> Iterator[TestClient]:
    env = {**oidc_env(provider), "INTENDANT_PACK_DIR": str(pack), "OTEL_SDK_DISABLED": "true"}
    build_pack_services(pack, env).import_directory.execute(
        build_scim_source(pack / "annuaire-demo")
    )
    with TestClient(create_app(env)) as api:
        yield api


def auth(provider: FakeProvider, *, admin: bool = False) -> dict[str, str]:
    user = "admin@intendant.test" if admin else "bruno.petit@exemple-industries.test"
    roles = ["administrateur_gouvernance"] if admin else ["comptable"]
    return {"Authorization": "Bearer " + provider.token(user, intendant_roles=roles)}


@given("des coûts et des événements dans deux unités")
def sample(pack: Path) -> None:
    log = JsonlAuditLog(pack / AUDIT_LOG)
    recorder = AuditRecorder(log, SystemClock(), "service:demo-s23", "documents")
    recorder.record("documents.lecture.lue", FR, outcome="lue", resource="ref-fr")
    recorder.record("documents.lecture.lue", DE, outcome="lue", resource="ref-de")
    rows = [
        {"type": "reservation", "id": "fr", "org_unit": FR, "amount": "1.25"},
        {"type": "reservation", "id": "de", "org_unit": DE, "amount": "2.50"},
    ]
    (pack / ".intendant" / f"couts-{MONTH}.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )


@then("le référent français voit ses coûts et sa configuration effective")
def costs(client: TestClient, provider: FakeProvider) -> None:
    headers = auth(provider)
    result = client.get(BASE + "/unites", params={"mois": MONTH}, headers=headers)
    assert result.status_code == 200
    units = {unit["uo"]: unit for unit in result.json()["unites"]}
    assert units[FR]["cout_eur"] == "1.25"
    assert DE not in units
    config = client.get("/v1/configuration-effective", params={"uo": FR}, headers=headers)
    assert config.status_code == 200
    assert config.json()["uo"] == FR


@then("l'export d'audit vérifié ne contient que son périmètre")
def verified_export(client: TestClient, provider: FakeProvider) -> None:
    headers = auth(provider)
    response = client.get(BASE + "/audit", headers=headers)
    assert response.status_code == 200
    [event] = response.json()["evenements"]
    assert event["ressource"] == "ref-fr"
    response = client.get(BASE + "/audit/export", headers=headers)
    assert response.status_code == 200
    assert response.headers["content-disposition"].startswith("attachment")
    assert "ref-fr" in response.text
    assert "ref-de" not in response.text


@when("un événement existant est modifié")
def corrupt(pack: Path) -> None:
    file = pack / AUDIT_LOG
    file.write_text(file.read_text().replace("ref-fr", "ref-alt"), encoding="utf-8")


@then("les événements et l'export de cette chaîne sont indisponibles")
def refuses_corrupt(client: TestClient, provider: FakeProvider) -> None:
    for path in ("/audit", "/audit/export"):
        response = client.get(BASE + path, headers=auth(provider))
        assert response.status_code == 409
        assert "ref-alt" not in response.text


@when(
    "l'administrateur met en pause Documents pour l'unité française",
    target_fixture="switch",
)
def pause(client: TestClient, provider: FakeProvider) -> dict[str, Any]:
    payload = {"uo": FR, "outil": "produit", "suspendu": True}
    assert client.put(BASE + "/arret", json=payload, headers=auth(provider)).status_code == 403
    scoped_admin = provider.token(
        "bruno.petit@exemple-industries.test", intendant_roles=["administrateur_gouvernance"]
    )
    outside_scope = client.put(
        BASE + "/arret",
        json={**payload, "uo": DE},
        headers={"Authorization": "Bearer " + scoped_admin},
    )
    assert outside_scope.status_code == 404
    audit_switch = client.put(
        BASE + "/arret",
        json={**payload, "outil": "audit"},
        headers=auth(provider, admin=True),
    )
    assert audit_switch.status_code == 422
    response = client.put(BASE + "/arret", json=payload, headers=auth(provider, admin=True))
    assert response.status_code == 200
    return dict(response.json())


@then(
    "la pause s'applique immédiatement à cette unité et ses descendantes mais pas à l'autre unité"
)
def inherited(client: TestClient, provider: FakeProvider, switch: dict[str, Any]) -> None:
    assert switch["suspendu"] is True
    headers = auth(provider, admin=True)
    for unit, pending in ((FR, True), (FR + "/comptabilite", True), (DE, False)):
        response = client.get(BASE + "/arret", params={"uo": unit}, headers=headers)
        assert response.status_code == 200
        assert response.json()["outils"][0]["effectif"] is pending


@then("la décision est enregistrée dans le journal vérifié")
def logged(client: TestClient, provider: FakeProvider) -> None:
    result = client.get(
        BASE + "/audit", params={"uo": FR}, headers=auth(provider, admin=True)
    ).json()
    assert result["chaine_verifiee"] is True
    assert any(
        event["action"] == "gouvernance.arret.modification" for event in result["evenements"]
    )


@pytest.fixture
def gateway(pack: Path) -> tuple[LlmGateway, ScriptedProvider]:
    model = ScriptedProvider(30, 20)
    return build_llm_gateway(pack, {"OTEL_SDK_DISABLED": "true"}, provider=model), model


def change_extraction(client: TestClient, provider: FakeProvider, *, suspended: bool) -> None:
    result = client.put(
        BASE + "/arret",
        headers=auth(provider, admin=True),
        json={"uo": FR, "outil": "extraction_llm", "suspendu": suspended},
    )
    assert result.status_code == 200


@when("l'administrateur suspend uniquement l'extraction LLM française")
def pause_extraction(
    gateway: tuple[LlmGateway, ScriptedProvider], client: TestClient, provider: FakeProvider
) -> None:
    assert not gateway[1].calls
    change_extraction(client, provider, suspended=True)


def complete(gateway: LlmGateway, task: str) -> None:
    gateway.complete(
        CompletionRequest(
            FR,
            "documents",
            task,
            Prompt("Classifier le document.", "Facture de démonstration."),
            max_output_tokens=128,
        )
    )


@then("une passerelle déjà ouverte bloque immédiatement l'extraction et autorise la classification")
def provider_guard(gateway: tuple[LlmGateway, ScriptedProvider]) -> None:
    llm, model = gateway
    with pytest.raises(CompletionPausedError, match="arret_gouvernance"):
        complete(llm, "extraction")
    assert not model.calls
    complete(llm, "classification")
    assert len(model.calls) == 1


@then("la levée de la pause permet de réutiliser cette même passerelle")
def provider_resume(
    gateway: tuple[LlmGateway, ScriptedProvider], client: TestClient, provider: FakeProvider
) -> None:
    change_extraction(client, provider, suspended=False)
    complete(gateway[0], "extraction")
    assert len(gateway[1].calls) == 2


@then("une pièce admise reste reprenable après la levée de la pause")
def retry_after_pause(client: TestClient, provider: FakeProvider, pack: Path) -> None:
    env = {"OTEL_SDK_DISABLED": "true"}
    content = b"<Document/>"
    digest = fingerprint(content)
    key = storage_key(FR, digest)
    document_store(pack, env).put(key, content, "application/xml")
    workflows = build_workflow_services(pack, env)
    try:
        run = workflows.start.execute(
            RunRequest(
                "document_recu",
                FR,
                {
                    "cle": key,
                    "empreinte": digest,
                    "source": "depot",
                    "type_mime": "application/xml",
                },
            )
        )
        assert run.status is RunStatus.EN_ATTENTE
        assert run.retryable

        admin = auth(provider, admin=True)
        visible = client.get("/v1/pieces-recues", params={"uo": FR}, headers=admin)
        assert visible.status_code == 200
        [piece] = visible.json()["pieces"]
        assert "suspendue" in piece["motif"]

        response = client.put(
            BASE + "/arret",
            headers=admin,
            json={"uo": FR, "outil": "produit", "suspendu": False},
        )
        assert response.status_code == 200
        resumed = workflows.retry(run.run_id)
        assert resumed.step == WAIT_STEP
        assert not resumed.retryable
    finally:
        workflows.close()
