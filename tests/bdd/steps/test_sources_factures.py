"""Parcours de configuration puis de relève réelle depuis l'API."""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, scenarios, then, when

from intendant.bootstrap import api, services
from intendant.gouvernance.entrypoints.http import ROLE
from intendant.organisation.domain.sectors import SECTOR_MODULES
from intendant.socle.identite.public import Identity
from tests.bdd.steps import test_controles_documents as controls
from tests.bdd.steps import test_ingestion as ingestion
from tests.bdd.steps.test_ingestion import Monde

pytestmark = pytest.mark.bdd
monde = ingestion.monde
scenarios("sources_factures.feature")
PATH = "/v1/factures/sources"
SECTORS = "/v1/secteurs-organisationnels"
ADMIN = "admin"
ORG_ADMIN = "admin-organisation"


class Verifier:
    def verify(self, token: str) -> Identity:
        if token == ORG_ADMIN:
            return Identity("demo-organisation", "admin@intendant.test", frozenset({ROLE}))
        roles = frozenset({ROLE}) if token == ADMIN else frozenset()
        return Identity("demo-source", "bruno.petit@exemple-industries.test", roles)


@given("un dossier d'import de démonstration")
def deposit(monde: Monde, tmp_path: Path) -> None:
    ingestion.pack_du_groupe(monde, tmp_path)
    ingestion.dossier_surveille(monde, controls.UNIT)
    controls.registre(monde)
    folder = monde.pack_dir / "depot" / controls.UNIT / "imports" / "reception"
    folder.mkdir(parents=True)
    (folder / "test.xml").write_bytes(controls._ubl("DEMO-SOURCE-1"))
    (folder.parent / "exterieur").symlink_to(tmp_path, target_is_directory=True)


@when("l'administrateur choisit ce dossier et lance la relève", target_fixture="client")
def select(monde: Monde, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(api, "_verifier", lambda _: Verifier())
    org = services.build_pack_services(monde.pack_dir)
    org.import_directory.execute(services.build_scim_source(monde.pack_dir / "annuaire-demo"))
    ap = api.create_app({"INTENDANT_PACK_DIR": str(monde.pack_dir), "OTEL_SDK_DISABLED": "true"})
    client = TestClient(ap, headers={"Authorization": "Bearer admin"})
    params = {"uo": controls.UNIT}
    browse = {**params, "type": "dossier"}
    folders = client.get(PATH + "/dossiers", params=browse)
    assert folders.status_code == 200
    assert folders.json()["dossiers"] == [{"nom": "reception", "relatif": "reception"}]
    assert (
        client.get(PATH + "/dossiers", params={**browse, "chemin": "../secret"}).status_code == 422
    )
    assert (
        client.get(PATH + "/dossiers", params={**browse, "chemin": "exterieur"}).status_code == 503
    )
    payload = {"type": "dossier", "cible": "reception"}
    assert (
        client.put(
            PATH, params=params, json=payload, headers={"Authorization": "Bearer lecteur"}
        ).status_code
        == 403
    )
    assert client.put(PATH, params={"uo": controls.GERMAN_UNIT}, json=payload).status_code == 404
    assert (
        client.put(PATH, params=params, json={**payload, "cible": "../secret"}).status_code == 422
    )
    response = client.put(PATH, params=params, json=payload)
    assert response.status_code == 200, response.text
    assert response.json()["source"] == {**payload, "dossier": None}
    report = client.post(PATH + "/releve", params=params)
    assert report.status_code == 200, report.text
    assert report.json()["bilan"] == {"admis": 1}
    return client


@when("l'administrateur importe une pièce sélectionnée sur son ordinateur", target_fixture="client")
def import_local(monde: Monde, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(api, "_verifier", lambda _: Verifier())
    org = services.build_pack_services(monde.pack_dir)
    org.import_directory.execute(services.build_scim_source(monde.pack_dir / "annuaire-demo"))
    app = api.create_app({"INTENDANT_PACK_DIR": str(monde.pack_dir), "OTEL_SDK_DISABLED": "true"})
    client = TestClient(app, headers={"Authorization": "Bearer admin"})
    route = PATH + "/import-local"
    params = {"uo": controls.UNIT, "nom": "locale.xml"}
    piece = controls._ubl("DEMO-IMPORT-LOCAL")
    assert (
        client.post(
            route, params=params, content=piece, headers={"Authorization": "Bearer lecteur"}
        ).status_code
        == 403
    )
    assert (
        client.post(route, params={**params, "uo": controls.GERMAN_UNIT}, content=piece).status_code
        == 404
    )
    report = client.post(route, params=params, content=piece)
    assert report.status_code == 200, report.text
    assert report.json()["bilan"] == {"admis": 1}
    repeat = client.post(route, params=params, content=piece)
    assert repeat.status_code == 200, repeat.text
    assert repeat.json()["bilan"] == {"doublon": 1}
    return client


@then("la pièce importée apparaît dans les factures de son unité")
def local_received(client: TestClient) -> None:
    result = client.get("/v1/pieces-recues", params={"reference": "DEMO-IMPORT-LOCAL"})
    assert result.status_code == 200, result.text
    [piece] = result.json()["pieces"]
    assert piece["reference"] == "DEMO-IMPORT-LOCAL"
    assert piece["source"] == "import-local"
    assert piece["uo"] == controls.UNIT


@then("les factures restent disponibles avec le secteur hérité puis la surcharge de la BU")
def sector_modules(client: TestClient) -> None:
    unit = controls.UNIT
    parent = unit.split("/", 1)[0]
    choice = {"secteur": "assurance"}
    org_admin = {"Authorization": f"Bearer {ORG_ADMIN}"}
    blocked = client.put(
        SECTORS, params={"uo": unit}, json=choice, headers={"Authorization": "Bearer lecteur"}
    )
    assert blocked.status_code == 403
    assert client.put(SECTORS, params={"uo": parent}, json=choice).status_code == 404
    assert client.put(SECTORS, params={"uo": controls.GERMAN_UNIT}, json=choice).status_code == 404
    assert client.put(SECTORS, params={"uo": unit}, json={"secteur": "inconnu"}).status_code == 422
    response = client.put(SECTORS, params={"uo": parent}, json=choice, headers=org_admin)
    assert response.status_code == 200, response.text
    state = client.get(SECTORS).json()
    inherited = next(item for item in state["unites"] if item["uo"] == unit)
    assert inherited == {
        "uo": unit,
        "choix": None,
        "secteur": "assurance",
        "origine": parent,
        "modules": list(SECTOR_MODULES["assurance"]),
    }
    local_received(client)
    dossier_id = create_claim(client, unit)
    response = client.put(SECTORS, params={"uo": unit}, json={"secteur": "btp"})
    assert response.status_code == 200
    own = next(item for item in response.json()["unites"] if item["uo"] == unit)
    assert own["origine"] == unit
    assert own["modules"] == list(SECTOR_MODULES["btp"])
    claims = SECTORS + "/modules/sinistres"
    assert client.get(claims, params={"uo": unit}).status_code == 404
    assert client.get(SECTORS + "/modules/chantiers", params={"uo": unit}).json()["dossiers"] == []
    local_received(client)
    assert client.put(SECTORS, params={"uo": unit}, json={"secteur": None}).status_code == 200
    [stored] = client.get(claims, params={"uo": unit}).json()["dossiers"]
    assert stored["id"] == dossier_id
    assert stored["etape"] == "instruction"
    local_received(client)


def create_claim(client: TestClient, unit: str) -> str:
    claims = SECTORS + "/modules/sinistres"
    params = {"uo": unit}
    payload = {"reference": "SIN-001", "intitule": "Déclaration de démonstration"}
    reader = {"Authorization": "Bearer lecteur"}
    assert client.post(claims, params=params, json=payload, headers=reader).status_code == 403
    assert client.get(claims, params={"uo": controls.GERMAN_UNIT}).status_code == 404
    response = client.post(claims, params=params, json=payload)
    assert response.status_code == 201, response.text
    entry = response.json()
    assert entry["etape"] == "declare"
    assert client.post(claims, params=params, json=payload).status_code == 409
    [listed] = client.get(claims, params=params, headers=reader).json()["dossiers"]
    assert listed == entry
    path = f"{claims}/{entry['id']}"
    assert client.put(path, params=params, json={"etape": "livre", "version": 1}).status_code == 422
    change = {"etape": "instruction", "version": 1}
    assert client.put(path, params=params, json=change).status_code == 200
    assert client.put(path, params=params, json=change).status_code == 409
    return str(entry["id"])


@then("la pièce est reçue par le circuit d'ingestion")
def received(client: TestClient) -> None:
    result: dict[str, Any] = client.get(
        "/v1/pieces-recues", params={"reference": "DEMO-SOURCE-1"}
    ).json()
    [piece] = result["pieces"]
    assert piece["reference"] == "DEMO-SOURCE-1"
    assert piece["source"] == "synchronisation"
