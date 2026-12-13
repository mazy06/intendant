"""Première tranche #63, depuis les pièces réelles et les droits de l'annuaire."""

import json
from typing import Any

import pytest
from httpx import Response
from pytest_bdd import given, scenarios, then, when

from intendant.bootstrap.services import build_pack_services, build_scim_source
from intendant.documents.entrypoints import http as documents_http
from intendant.socle.orchestration.infrastructure.checkpointers import CheckpointStore
from intendant.socle.orchestration.infrastructure.runner import LangGraphRunner
from tests.bdd.steps import test_controles_documents as controls
from tests.bdd.steps import test_ingestion as ingestion
from tests.bdd.steps import test_validation_documents as validation
from tests.bdd.steps.test_ingestion import Monde, _drop, _edit, _events, _overlay

pytestmark = pytest.mark.bdd
monde = ingestion.monde
client = validation.client
scenarios("contexte_fournisseur.feature")
ROUTE = "/v1/pieces-recues/{piece}/contexte-fournisseur"
REVIEW = ROUTE + "/revues/{source}"


def _prepare(monde: Monde, tmp_path: Any) -> None:
    ingestion.pack_du_groupe(monde, tmp_path)
    controls.registre(monde)
    ingestion.dossier_surveille(monde, controls.UNIT)


def _ids(monde: Monde) -> list[str]:
    return [event.resource for event in _events(monde) if event.action == "workflow.start"]


@given("deux factures du même fournisseur approuvées dans deux unités")
def approved(monde: Monde, tmp_path: Any) -> None:
    _prepare(monde, tmp_path)
    ingestion.dossier_surveille(monde, controls.OTHER_UNIT)
    _drop(monde, "facture-1.xml", controls._ubl("CTX-1"), controls.UNIT)
    content = controls._ubl("CTX-2").replace(b"Fournitures du Canal", b"Canal Industrie")
    _drop(monde, "facture-2.xml", content, controls.OTHER_UNIT)
    ingestion.releve(monde, controls.UNIT)
    ingestion.releve(monde, controls.OTHER_UNIT)


@given("une facture du fournisseur en attente de validation")
def awaiting(monde: Monde, tmp_path: Any) -> None:
    _prepare(monde, tmp_path)
    _edit(_overlay(monde, controls.UNIT), "products.documents.types.facture.max_auto_amount", 0)
    _drop(monde, "facture.xml", controls._ubl("CTX-3"))
    ingestion.releve(monde, controls.UNIT)


@given("une autre facture approuvée et une facture en attente pour ce fournisseur")
def more_invoices(monde: Monde) -> None:
    _drop(monde, "facture-4.xml", controls._ubl("CTX-4"), controls.UNIT)
    ingestion.releve(monde, controls.UNIT)
    _edit(_overlay(monde, controls.UNIT), "products.documents.types.facture.max_auto_amount", 0)
    _drop(monde, "facture-5.xml", controls._ubl("CTX-5"), controls.UNIT)
    ingestion.releve(monde, controls.UNIT)


def _context(monde: Monde, api_client: Any) -> Response:
    first, second = _ids(monde)
    return api_client.get(
        ROUTE.format(piece=first), params=[("sources", second), ("sources", first)]
    )


@when("le comptable consulte le contexte à partir de ces factures", target_fixture="context")
def consult(monde: Monde, client: Any) -> dict[str, Any]:
    response = _context(monde, client())
    assert response.status_code == 200, response.text
    return dict(response.json())


@when(
    "le comptable ouvre le contexte depuis la liste filtrée à la première facture",
    target_fixture="context",
)
def discover(monde: Monde, client: Any) -> dict[str, Any]:
    api = client()
    first, _ = _ids(monde)
    listing = api.get("/v1/pieces-recues", params={"reference": "CTX-1"})
    assert listing.status_code == 200, listing.text
    assert [piece["id"] for piece in listing.json()["pieces"]] == [first]
    response = api.get(ROUTE.format(piece=first))
    assert response.status_code == 200, response.text
    return dict(response.json())


@then("chaque libellé porte sa propre source et la divergence demande une vérification")
def provenance(monde: Monde, context: dict[str, Any]) -> None:
    first, second = _ids(monde)
    assert context["tva"] == controls.VAT
    assert context["a_verifier"] is True
    assert [
        (value["nom"], value["source"]["piece_id"], value["source"]["reference"])
        for value in context["observations"]
    ] == [("Fournitures du Canal", first, "CTX-1"), ("Canal Industrie", second, "CTX-2")]
    assert controls.IBAN not in str(context)


@when("le comptable retient le nom de la deuxième facture avec un motif")
def choose_name(monde: Monde, client: Any) -> None:
    first, second = _ids(monde)
    route = REVIEW.format(piece=first, source=second)
    api = client()
    view = api.get(route)
    assert view.status_code == 200, view.text
    assert view.json()["modifiable"] is True
    payload = {
        "version": view.json()["version"],
        "piece_retenue": second,
        "motif": "Dénomination confirmée par le fournisseur.",
    }
    assert client("lecteur").post(route, json=payload).status_code == 404
    assert api.post(route, json={**payload, "version": "0" * 64}).status_code == 409
    decision = api.post(route, json=payload)
    assert decision.status_code == 200, decision.text
    assert api.post(route, json=payload).json() == decision.json()
    assert api.post(route, json={**payload, "piece_retenue": first}).status_code == 409


@then("la décision est visible sur les deux factures avec leurs libellés d'origine")
def retained(monde: Monde, client: Any) -> None:
    first, second = _ids(monde)
    for anchor, other in ((first, second), (second, first)):
        response = client("lecteur").get(ROUTE.format(piece=anchor))
        assert response.status_code == 200
        context = response.json()
        assert context["a_verifier"] is False
        [review] = context["revues"]
        assert review["source_piece_id"] == other
        decision = review["decision"]
        assert decision["nom_retenu"] == "Canal Industrie"
        assert decision["motif"] == "Dénomination confirmée par le fournisseur."
        assert {item["nom"] for item in decision["sources"]} == {
            "Canal Industrie",
            "Fournitures du Canal",
        }
        assert {item["source"]["piece_id"] for item in decision["sources"]} == {first, second}


@then("les pages du contexte ne contiennent que les factures approuvées sans doublon")
def paginated(monde: Monde, client: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(documents_http, "_SUPPLIER_PAGE_SIZE", 1)
    first, *_ = _ids(monde)
    api = client()
    first_page = api.get(ROUTE.format(piece=first), params={"page": 1})
    second_page = api.get(ROUTE.format(piece=first), params={"page": 2})
    assert first_page.status_code == second_page.status_code == 200
    pages = [first_page.json(), second_page.json()]
    assert [page["page_suivante"] for page in pages] == [True, False]
    assert [
        [observation["source"]["reference"] for observation in page["observations"]]
        for page in pages
    ] == [["CTX-1", "CTX-4"], ["CTX-1", "CTX-2"]]


@when(
    "le comptable consulte puis reçoit une nouvelle facture approuvée de ce fournisseur",
    target_fixture="indexed_client",
)
def warm_index(monde: Monde, client: Any) -> Any:
    first, _ = _ids(monde)
    api = client()
    initial = api.get(ROUTE.format(piece=first))
    assert initial.status_code == 200
    assert len(initial.json()["observations"]) == 2
    _drop(monde, "facture-6.xml", controls._ubl("CTX-6"), controls.UNIT)
    ingestion.releve(monde, controls.UNIT)
    return api


@then("le contexte retrouve la nouvelle facture sans reparcourir tout l'historique")
def incremental(monde: Monde, indexed_client: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def unexpected_scan(*_args: Any) -> None:
        pytest.fail("L'index ne doit pas parcourir l'historique des traitements.")

    monkeypatch.setattr(LangGraphRunner, "_latest_checkpoints", unexpected_scan)
    first, _, new = _ids(monde)
    read_data = CheckpointStore.read_data
    projected: list[str] = []

    def observe_read(store: CheckpointStore, workflow: str, run_id: str) -> Any:
        projected.append(run_id)
        return read_data(store, workflow, run_id)

    monkeypatch.setattr(CheckpointStore, "read_data", observe_read)
    response = indexed_client.get(ROUTE.format(piece=first))
    assert response.status_code == 200, response.text
    assert [row["source"]["reference"] for row in response.json()["observations"]] == [
        "CTX-1",
        "CTX-6",
        "CTX-2",
    ]
    assert projected == [new]
    assert indexed_client.get(ROUTE.format(piece=first)).status_code == 200
    assert projected == [new]


@when("le comptable perd l'accès à la deuxième unité", target_fixture="revoked_client")
def revoke(monde: Monde, client: Any) -> Any:
    first, _ = _ids(monde)
    api = client()
    assert len(api.get(ROUTE.format(piece=first)).json()["observations"]) == 2
    scim = monde.pack_dir / "annuaire-demo"
    group_path = scim / "Groups.json"
    payload = json.loads(group_path.read_text(encoding="utf-8"))
    group = next(
        item for item in payload["Resources"] if item["displayName"] == "GRP-FR-EQUIPEMENTS"
    )
    group["members"] = [member for member in group["members"] if member["value"] != "u-002"]
    group_path.write_text(json.dumps(payload), encoding="utf-8")
    build_pack_services(monde.pack_dir).import_directory.execute(build_scim_source(scim))
    return api


@then("la deuxième facture disparaît du contexte et ne peut pas servir de référence")
def removed(monde: Monde, revoked_client: Any) -> None:
    first, second = _ids(monde)
    response = _context(monde, revoked_client)
    assert response.status_code == 200, response.text
    context = response.json()
    assert context["a_verifier"] is False
    assert [row["source"]["piece_id"] for row in context["observations"]] == [first]
    discovered = revoked_client.get(ROUTE.format(piece=first))
    assert discovered.status_code == 200
    assert discovered.json()["observations"] == context["observations"]
    assert not discovered.json()["page_suivante"]
    assert discovered.json()["revues"] == []
    review = REVIEW.format(piece=first, source=second)
    assert revoked_client.get(review).status_code == 404
    assert (
        revoked_client.post(
            review, json={"version": "0" * 64, "piece_retenue": second, "motif": "Motif"}
        ).status_code
        == 404
    )
    denied = revoked_client.get(ROUTE.format(piece=second))
    absent = revoked_client.get(ROUTE.format(piece="document_recu-" + "0" * 32))
    assert denied.status_code == 404
    assert denied.json() == absent.json()


@then("son contexte fournisseur est indisponible")
def unavailable(monde: Monde, client: Any) -> None:
    [piece] = _ids(monde)
    response = client().get(ROUTE.format(piece=piece))
    assert response.status_code == 404
    assert response.json() == {"detail": "Contexte fournisseur indisponible."}
