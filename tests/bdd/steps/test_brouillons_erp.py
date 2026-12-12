"""Relève réelle, décision S18 et contrat HTTP des ERP simulés."""

from __future__ import annotations

import csv
import json
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

import pytest
import urllib3
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, scenarios, then, when
from typer.testing import CliRunner

from intendant.bootstrap import api, cli, services
from intendant.documents.infrastructure import sources as document_sources
from intendant.socle.identite.public import Identity
from tests.bdd.steps import test_controles_documents as s17
from tests.bdd.steps import test_extraction_pdf as s16
from tests.bdd.steps import test_ingestion as ingestion
from tests.bdd.steps import test_validation_documents as s18
from tests.bdd.steps.test_ingestion import Monde, _drop, _edit, _events, _overlay

pytestmark = pytest.mark.bdd
scenarios("brouillons_erp.feature")
monde, rejeu = ingestion.monde, s16.rejeu


class ERP:
    def __init__(self) -> None:
        self.created: list[tuple[str, dict[str, Any]]] = []
        self.failure = False
        self.offline = False

    def request(self, method: str, url: str, **kwargs: Any) -> urllib3.BaseHTTPResponse:
        path = unquote(urlsplit(url).path)
        body = kwargs.get("json", {})
        if self.offline:
            raise urllib3.exceptions.HTTPError("ERP indisponible")
        if path.endswith("/search_read"):
            rows = [{"id": 8, "amount": 20, "price_include": False}]
            if "account.move" in path:
                rows = [{"id": 42, "state": "draft"}] if self.created else []
            if "account.tax" in path:
                assert ["id", "=", 8] in body["domain"]
            return urllib3.HTTPResponse(body=json.dumps(rows).encode(), status=200)
        if method == "GET":
            rows = [{"name": "SUP-001"}] if path.endswith("/Supplier") else []
            if path.endswith("/Purchase Invoice") and self.created:
                rows = [{"name": "PI-0001", "docstatus": 0}]
            return urllib3.HTTPResponse(body=json.dumps({"data": rows}).encode(), status=200)
        assert method == "POST"
        if path.endswith("/account.move/create"):
            self.created.append(("odoo", body["vals_list"][0]))
            response: Any = [42]
        else:
            assert path.endswith("/Purchase Invoice")
            self.created.append(("erpnext", body))
            response = {"data": {"name": "PI-0001", "docstatus": 0}}
        if self.failure:
            self.failure = False
            self.offline = True
            raise urllib3.exceptions.HTTPError("Réponse perdue")
        return urllib3.HTTPResponse(body=json.dumps(response).encode(), status=200)


@pytest.fixture
def erp(monkeypatch: pytest.MonkeyPatch) -> ERP:
    target = ERP()
    monkeypatch.setattr(
        urllib3.PoolManager, "request", lambda _, *a, **kw: target.request(*a, **kw)
    )
    for name, value in {
        "ODOO_FR_URL": "http://odoo.test",
        "ERPNEXT_DE_URL": "http://erpnext.test",
        "INTENDANT_ODOO_DRAFT_DATABASE": "demo",
        "INTENDANT_ODOO_DRAFT_API_KEY": "fictive",
        "INTENDANT_ODOO_DRAFT_EXPENSE_ACCOUNT": "10",
        "INTENDANT_ODOO_DRAFT_TAX_ID": "8",
        "INTENDANT_ERPNEXT_DRAFT_API_KEY": "fictive",
        "INTENDANT_ERPNEXT_DRAFT_API_SECRET": "fictif",
        "INTENDANT_ERPNEXT_DRAFT_COMPANY": "Exemple Deutschland GmbH",
        "INTENDANT_ERPNEXT_DRAFT_EXPENSE_ACCOUNT": "Charges - ED",
        "INTENDANT_ERPNEXT_DRAFT_TAX_ACCOUNT": "TVA - ED",
    }.items():
        monkeypatch.setenv(name, value)
    return target


class Verifier:
    def verify(self, _token: str) -> Identity:
        return Identity("demo-s19", "admin@intendant.test", frozenset({"comptable", "daf"}))


def _received(monde: Monde, tmp_path: Any, unit: str) -> None:
    ingestion.pack_du_groupe(monde, tmp_path)
    ingestion.dossier_surveille(monde, unit)
    _edit(_overlay(monde, unit), "products.documents.types.facture.max_auto_amount", 0)
    s17.registre(monde)
    if unit == s17.GERMAN_UNIT:
        s17.facture_allemande(monde)
    else:
        _drop(monde, "facture.xml", s17._ubl("F-19"), unit)


@given(parsers.parse('une facture reçue dans "{unit}" avec le connecteur "{kind}"'))
def received(monde: Monde, tmp_path: Any, erp: ERP, unit: str, kind: str) -> None:
    _received(monde, tmp_path, unit)
    assert kind == ("erpnext" if unit == s17.GERMAN_UNIT else "odoo")
    if unit == s17.OTHER_UNIT:
        _edit(
            _overlay(monde, unit),
            "connectors.erp",
            {"type": "odoo", "endpoint": "http://odoo.test"},
        )
    ingestion.releve(monde, unit)
    assert not erp.created


@given(parsers.parse('une facture reçue dans "{unit}" sans ERP'))
def no_erp(monde: Monde, tmp_path: Any, unit: str) -> None:
    _received(monde, tmp_path, unit)
    overlay = monde.pack_dir / "overlays/exemple-france/_entite.yaml"
    overlay.write_text("locale: {language: fr, timezone: Europe/Paris}\n")
    ingestion.releve(monde, unit)


def _run_id(monde: Monde) -> str:
    return next(e.resource for e in _events(monde) if e.action == "workflow.start")


def _decide(monde: Monde, monkeypatch: pytest.MonkeyPatch, decision: str, **fields: Any) -> None:
    monkeypatch.setattr(api, "_verifier", lambda _: Verifier())
    org = services.build_pack_services(monde.pack_dir)
    org.import_directory.execute(services.build_scim_source(monde.pack_dir / "annuaire-demo"))
    monkeypatch.setenv("INTENDANT_PACK_DIR", str(monde.pack_dir))
    with TestClient(api.create_app(), headers={"Authorization": "Bearer demo"}) as client:
        response = client.post(
            f"/v1/validations/{_run_id(monde)}/decision",
            json={
                "version": 1,
                "decision": decision,
                "motif": "Relecture de démonstration",
                **fields,
            },
        )
    assert response.status_code == 200, response.text


@when("le comptable valide cette facture")
def validates(monde: Monde, monkeypatch: pytest.MonkeyPatch) -> None:
    _decide(monde, monkeypatch, "valider")


@when("le comptable rejette cette facture")
def rejects(monde: Monde, monkeypatch: pytest.MonkeyPatch) -> None:
    _decide(monde, monkeypatch, "rejeter")


@when("le comptable valide la correction du numéro")
def corrects(monde: Monde, monkeypatch: pytest.MonkeyPatch) -> None:
    _decide(monde, monkeypatch, "valider", corrections={"numero": "F-19-C"})


@then(parsers.parse('la référence envoyée est "{number}"'))
def corrected_reference(erp: ERP, number: str) -> None:
    assert erp.created[0][1]["ref"] == number


@given("un ERP qui devient indisponible après avoir créé le brouillon")
def unavailable(erp: ERP) -> None:
    erp.failure = True


@when("l'opérateur reprend l'envoi après redémarrage")
def retry(monde: Monde, erp: ERP) -> None:
    assert len(erp.created) == 1
    erp.offline = False
    command = ["workflow", "retry", str(monde.pack_dir), _run_id(monde)]
    result = CliRunner().invoke(cli.app, command)
    assert result.exit_code == 0, result.output
    assert CliRunner().invoke(cli.app, command).exit_code == 1


def _listed(status: str) -> list[dict[str, Any]]:
    with TestClient(api.create_app(), headers={"Authorization": "Bearer demo"}) as client:
        response = client.get("/v1/pieces-recues", params={"reference": "F-19", "statut": status})
        assert response.status_code == 200
        return list(response.json()["pieces"])


@then("la facture validée figure parmi les traitements en échec")
def failed_piece() -> None:
    [piece] = _listed("echec")
    assert piece["validation"] == "validee"
    assert piece["action_erp"]["statut"] == "a_reprendre"
    assert _listed("termine") == []


@then("la facture figure de nouveau parmi les traitements terminés")
def finished_piece() -> None:
    [piece] = _listed("termine")
    assert piece["action_erp"]["statut"] == "brouillon_cree"
    assert _listed("echec") == []


@then(parsers.parse('"{kind}" contient un seul brouillon pour la facture'))
def draft(monde: Monde, erp: ERP, kind: str) -> None:
    [(destination, values)] = erp.created
    assert destination == kind
    assert values.get("state") == "draft" if kind == "odoo" else values.get("docstatus") == 0
    assert "iban" not in repr(values).lower()
    [run] = s17._runs(monde)
    assert run["data"]["action_erp"]["statut"] == "brouillon_cree"


@then("un seul CSV est créé pour la facture")
def exported(monde: Monde) -> None:
    [file] = list((monde.pack_dir / ".intendant" / "exports-documents").rglob("*.csv"))
    with file.open(newline="") as stream:
        [row] = list(csv.DictReader(stream))
    assert row["numero"] == "F-19"


@then("aucune écriture n'est effectuée")
def no_write(monde: Monde, erp: ERP) -> None:
    assert not erp.created
    assert not list((monde.pack_dir / ".intendant" / "exports-documents").rglob("*.csv"))


class Mailbox:
    def __init__(self) -> None:
        self.message = b""
        self.calls: list[str] = []
        self.seen = False

    def login(self, _user: str, _password: str) -> None:
        pass

    def select(self, _box: str) -> tuple[str, list[bytes]]:
        return "OK", []

    def logout(self) -> None:
        pass

    def uid(self, command: str, *args: str) -> tuple[str, list[Any]]:
        self.calls.append(command + " " + " ".join(args))
        if command == "SEARCH":
            return "OK", [b"" if self.seen else b"1"]
        if command == "STORE":
            self.seen = r"(\Seen)" in args
            return "OK", []
        if args[-1] == "(RFC822.SIZE)":
            return "OK", [f"1 (RFC822.SIZE {len(self.message)})".encode()]
        assert args[-1] == "(BODY.PEEK[])"
        return "OK", [(b"1", self.message)]


@pytest.fixture
def mailbox(monkeypatch: pytest.MonkeyPatch) -> Mailbox:
    box = Mailbox()
    monkeypatch.setattr(document_sources, "_connect", lambda _: box)
    monkeypatch.setenv("DEMO_BOITE_PASSWORD", "fictif")
    return box


@given("un e-mail avec une facture PDF fiable")
def email_invoice(monde: Monde, tmp_path: Path, rejeu: s16.Rejeu, mailbox: Mailbox) -> None:
    ingestion.pack_du_groupe(monde, tmp_path)
    ingestion.dossier_surveille(monde, s17.UNIT)
    s17.registre(monde)
    s18.facture_pdf(monde, rejeu, "0.99")
    pdf = monde.folders[s17.UNIT] / "facture.pdf"
    message = EmailMessage()
    message["From"] = "fournisseur@exemple.test"
    message.set_content("Facture de démonstration")
    message.add_attachment(
        pdf.read_bytes(), maintype="application", subtype="pdf", filename=pdf.name
    )
    mailbox.message = message.as_bytes()
    pdf.unlink()
    _edit(
        monde.pack_dir / "pack.yaml",
        "defaults.products.documents.sources.boite",
        {
            "kind": "imap",
            "host": "imap.exemple.test",
            "user": "demo",
            "password": "env://DEMO_BOITE_PASSWORD",
        },
    )


@when("la relève de la boîte reçoit le message")
def read_mail(monde: Monde, erp: ERP, mailbox: Mailbox) -> None:
    assert not erp.created
    ingestion.releve(monde, s17.UNIT)
    assert monde.exit_code == 0, monde.output
    assert erp.created, (monde.output, mailbox.calls)


@then("le message est marqué comme traité")
def mail_seen(mailbox: Mailbox) -> None:
    assert mailbox.seen
