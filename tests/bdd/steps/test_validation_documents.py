"""Parcours S18 par la relève, les checkpoints et les routes HTTP réelles."""

from __future__ import annotations

import io
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when
from reportlab.pdfgen.canvas import Canvas

from intendant.bootstrap import api, services
from intendant.socle.identite.public import Identity
from intendant.socle.orchestration.public import Decision, DecisionRefusedError
from tests.bdd.steps import test_controles_documents as s17
from tests.bdd.steps import test_extraction_pdf as s16
from tests.bdd.steps import test_ingestion as ingestion
from tests.bdd.steps.test_ingestion import Monde, _drop, _edit, _events, _overlay

pytestmark = pytest.mark.bdd
scenarios("validation_documents.feature")
monde, rejeu, UNIT = ingestion.monde, s16.rejeu, s17.UNIT
ACTOR = "oidc:validation-demo"

given("le pack du groupe Exemple Industries")(ingestion.pack_du_groupe)
given(parsers.parse('le dossier surveillé de "{org_unit}"'))(ingestion.dossier_surveille)
given("un fournisseur référencé dans cette unité")(s17.registre)
given(parsers.parse('une facture fournisseur "{number}" conforme'))(s17.conforme)
given(parsers.parse('une facture fournisseur "{number}" avec "{defaut}"'))(s17.avec_defaut)
given("une facture électronique du fournisseur de démonstration allemand dans son unité")(
    s17.facture_allemande
)
when(parsers.parse('on relève les sources de "{org_unit}"'))(ingestion.releve)


@given(parsers.parse('une facture PDF dont les preuves ont une confiance de "{score}"'))
def facture_pdf(monde: Monde, rejeu: s16.Rejeu, score: str) -> None:
    s16.route(monde)
    fields = {
        **s16.CHAMPS,
        "fournisseur_tva": (s17.VAT, f"TVA fournisseur {s17.VAT}"),
        "fournisseur_iban": (s17.IBAN, f"IBAN fournisseur {s17.IBAN}"),
    }
    out = io.BytesIO()
    pdf = Canvas(out, pagesize=(390, 400), invariant=True)
    for index, (_, label) in enumerate(fields.values()):
        pdf.drawString(30, 370 - index * 30, label)
    pdf.save()
    _drop(monde, "facture.pdf", out.getvalue())
    proofs = {
        name: {"confiance": float(score), "citations": [{"page": 1, "texte": text}]}
        for name, (_, text) in fields.items()
    }
    rejeu.reponses[:] = [
        json.dumps({"type": "facture", "piece_unique": True}),
        json.dumps({"champs": {name: pair[0] for name, pair in fields.items()}, "preuves": proofs}),
    ]


@given(parsers.parse("un plafond automatique de {amount:d} euros dans cette unité"))
def plafond(monde: Monde, amount: int) -> None:
    overlay = _overlay(monde, UNIT)
    _edit(overlay, "products.documents.max_auto_amount", amount)
    _edit(overlay, "products.documents.types.facture.max_auto_amount", amount)
    _edit(overlay, "products.documents.types.avoir.max_auto_amount", amount)
    _edit(overlay, "products.documents.types.note_de_frais.max_auto_amount", amount)


class Verifier:
    def verify(self, token: str) -> Identity:
        users = {
            "comptable": ("bruno.petit", frozenset({"comptable"})),
            "lecteur": ("bruno.petit", frozenset()),
            "autre": ("clara.weber", frozenset({"comptable"})),
        }
        name, roles = users[token]
        return Identity("validation-demo", f"{name}@exemple-industries.test", roles)


@pytest.fixture
def client(monde: Monde, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr(api, "_verifier", lambda _: Verifier())
    pack = services.build_pack_services(monde.pack_dir, {"INTENDANT_ACTOR": "local:demo"})
    pack.import_directory.execute(services.build_scim_source(monde.pack_dir / "annuaire-demo"))

    def build(account: str = "comptable") -> TestClient:
        env = {"INTENDANT_PACK_DIR": str(monde.pack_dir), "OTEL_SDK_DISABLED": "true"}
        return TestClient(api.create_app(env), headers={"Authorization": f"Bearer {account}"})

    return build


def _id(monde: Monde) -> str:
    return next(e.resource for e in _events(monde) if e.action == "workflow.start")


def _state(monde: Monde) -> dict[str, Any]:
    [run] = s17._runs(monde)
    return run


@then("la version 1 est validée automatiquement")
def automatique(monde: Monde, client: Any) -> None:
    run = _state(monde)
    assert run.get("decision") == "approuve_auto"
    assert run["data"]["validation"]["version"] == 1
    assert run["data"]["validation"]["statut"] == "automatique"
    [entry] = [e for e in _events(monde) if e.action == "documents.validation"]
    assert entry.outcome == "automatique"
    assert dict(entry.details)["version"] == 1
    [receipt] = client().get("/v1/pieces-recues").json()["pieces"]
    assert receipt["validation"] == "automatique"
    assert next(step for step in receipt["etapes"] if step["code"] == "decision_document") == {
        "code": "decision_document",
        "libelle": "Validation",
        "statut": "terminee",
    }


@then("la pièce attend un valideur avec ses preuves positionnées")
def revue_pdf(monde: Monde, client: Any) -> None:
    response = client().get(f"/v1/validations/{_id(monde)}")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["version"] == 1
    assert data["confiance"] in (0.91, 0.99)
    assert data["preuves"]["numero"]["zones"][0]["page"] == 1
    assert _state(monde)["data"]["validation"]["statut"] == "en_attente"


@then(parsers.parse('la file de validation propose la pièce avec le motif "{motif}"'))
def file_avec_motif(monde: Monde, client: Any, motif: str) -> None:
    [piece] = client().get("/v1/validations").json()["pieces"]
    assert piece["id"] == _id(monde)
    assert motif in piece["motifs"]


@then("seuls les comptables autorisés de cette unité peuvent décider")
def autorisations(monde: Monde, client: Any) -> None:
    path = f"/v1/validations/{_id(monde)}"
    [piece] = client().get("/v1/validations").json()["pieces"]
    assert piece["id"] == _id(monde)
    for token in ("lecteur", "autre"):
        assert client(token).get("/v1/validations").json()["pieces"] == []
        assert client(token).get(path).status_code == 404
        assert (
            client(token)
            .post(path + "/decision", json={"version": 1, "decision": "valider"})
            .status_code
            == 404
        )
    workflows = services.build_workflow_services(monde.pack_dir, {"OTEL_SDK_DISABLED": "true"})
    try:
        with pytest.raises(DecisionRefusedError, match="revue versionnée"):
            workflows.resume.execute(_id(monde), UNIT, Decision.APPROUVE)
    finally:
        workflows.close()
    [attempt] = [e for e in _events(monde) if e.action == "workflow.resume"]
    assert attempt.outcome == "refuse"


@then("les files des deux comptables restent distinctes")
def files_distinctes(client: Any) -> None:
    for token, unit, reference in [
        ("comptable", UNIT, "F-42"),
        ("autre", s17.GERMAN_UNIT, "R-42"),
    ]:
        [piece] = client(token).get("/v1/validations").json()["pieces"]
        assert (piece["uo"], piece["reference"]) == (unit, reference)


@when("le comptable valide la correction du numéro après réouverture de l'API")
def corriger(monde: Monde, client: Any) -> None:
    path = f"/v1/validations/{_id(monde)}"
    with client() as before:
        assert before.get(path).json()["version"] == 1
    with client() as restarted:
        payload = {"version": 1, "decision": "valider", "corrections": {"numero": "F-42-REV"}}
        assert restarted.post(path + "/decision", json=payload).status_code == 422
        response = restarted.post(path + "/decision", json={**payload, "motif": "Référence relue"})
        assert response.status_code == 200, response.text


@then("la décision est enregistrée avec l'acteur et la version 2")
def decision_tracee(monde: Monde) -> None:
    run = _state(monde)
    assert run["decision"] == "approuve"
    decision = run["data"]["validation"]
    assert decision["acteur"] == ACTOR
    assert decision["version"] == 2
    [entry] = [e for e in _events(monde) if e.action == "documents.validation"]
    assert entry.actor == ACTOR
    assert entry.outcome == "corrigee"
    assert dict(entry.details)["version"] == 2
    assert "Référence relue" not in str(entry)


@then("la correction du numéro est un candidat d'évaluation versionné")
def candidat(monde: Monde) -> None:
    data = _state(monde)["data"]
    assert data["champs"]["numero"] == "F-42-REV"
    assert data["candidat_evaluation"]["corrections"]["numero"] == {
        "avant": "F-42",
        "apres": "F-42-REV",
    }
    assert data["candidat_evaluation"]["version"] == 2


@then("un envoi sur l'ancienne version est refusé")
def ancienne_version(monde: Monde, client: Any) -> None:
    response = client().post(
        f"/v1/validations/{_id(monde)}/decision", json={"version": 1, "decision": "valider"}
    )
    assert response.status_code == 409


@when("le comptable rejette la pièce avec un motif")
def rejeter(monde: Monde, client: Any) -> None:
    route = f"/v1/validations/{_id(monde)}/decision"
    data = {"version": 1, "decision": "rejeter"}
    assert client().post(route, json=data).status_code == 422
    assert (
        client().post(route, json={**data, "motif": "Document hors périmètre"}).status_code == 200
    )


@then("la pièce rejetée sort de la file de validation")
def hors_file(monde: Monde, client: Any) -> None:
    assert _state(monde)["decision"] == "rejete"
    assert client().get("/v1/validations").json()["pieces"] == []


@given("un lot PDF de deux factures à valider")
def lot(monde: Monde, rejeu: s16.Rejeu) -> None:
    s16.route(monde)
    s16.depot_lot(monde)
    s16.lot_valide(rejeu)


@when("le comptable valide la première facture du lot")
def valider_premiere(client: Any) -> None:
    with client() as api_client:
        first, second = api_client.get("/v1/validations").json()["pieces"]
        assert [first["reference"], second["reference"]] == ["F-42", "F-43"]
        route = f"/v1/validations/{first['id']}"
        assert api_client.get(route).json()["plage_pdf"] == {"debut": 1, "fin": 2}
        response = api_client.post(route + "/decision", json={"version": 1, "decision": "valider"})
        assert response.status_code == 200, response.text


@then("seule la seconde facture du lot reste à valider")
def seconde_en_file(monde: Monde, client: Any) -> None:
    with client() as api_client:
        [second] = api_client.get("/v1/validations").json()["pieces"]
        assert second["reference"] == "F-43"
        route = f"/v1/validations/{second['id']}"
        assert api_client.get(route).json()["plage_pdf"] == {"debut": 4, "fin": 4}
        response = api_client.post(
            route + "/decision", json={"version": 1, "decision": "rejeter", "motif": "Hors dossier"}
        )
        assert response.status_code == 200, response.text
        assert api_client.get("/v1/validations").json()["pieces"] == []
    run = _state(monde)
    assert run["decision"] == "approuve"
    assert [piece["validation"]["statut"] for piece in run["data"]["pieces"]] == [
        "validee",
        "rejetee",
    ]


@then("une seule des deux validations simultanées est enregistrée")
def une_decision(monde: Monde, client: Any) -> None:
    route = f"/v1/validations/{_id(monde)}/decision"
    barrier = Barrier(2, timeout=5)

    def submit() -> int:
        with client() as api_client:
            barrier.wait()
            return api_client.post(route, json={"version": 1, "decision": "valider"}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        requests = [pool.submit(submit) for _ in range(2)]
        assert sorted(request.result() for request in requests) == [200, 409]
    [entry] = [e for e in _events(monde) if e.action == "documents.validation"]
    assert entry.outcome == "validee"
    assert dict(entry.details)["version"] == 2
