"""Vérification de S17 par la relève, avec UBL et checkpoints réels."""

from __future__ import annotations

import json
from typing import Any
from xml.sax.saxutils import escape

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from intendant.bootstrap.services import WORKFLOW_STORE
from intendant.socle.orchestration.infrastructure.checkpointers import sqlite_store
from tests.bdd.steps import test_ingestion as ingestion
from tests.bdd.steps.test_ingestion import Monde, _drop, _edit, _events, _overlay

pytestmark = pytest.mark.bdd
scenarios("controles_documents.feature")
monde = ingestion.monde
UNIT = "exemple-france/bu-services"
OTHER_UNIT = "exemple-france/bu-equipements"
GERMAN_UNIT = "exemple-deutschland/bu-equipements"
VAT = "FR17655830420"
SIREN = "655830420"
SIRET = "65583042000007"
IBAN = "FR7699969693287090321739968"
NEW_IBAN = "FR7699982982697594210872848"
CHECKS = {
    "totaux_coherents",
    "format_siren",
    "format_tva_intracom",
    "format_iban",
    "date_valide",
    "doublon",
}

given("le pack du groupe Exemple Industries")(ingestion.pack_du_groupe)
given(parsers.parse('le dossier surveillé de "{org_unit}"'))(ingestion.dossier_surveille)
when(parsers.parse('on relève les sources de "{org_unit}"'))(ingestion.releve)


@given("les factures de ce scénario sont relues par un comptable")
def revue_explicite(monde: Monde) -> None:
    for unit in (UNIT, OTHER_UNIT, GERMAN_UNIT):
        _edit(_overlay(monde, unit), "products.documents.types.facture.max_auto_amount", 0)


@given("un fournisseur référencé dans cette unité")
def registre(monde: Monde) -> None:
    for unit in (UNIT, OTHER_UNIT):
        path = monde.pack_dir / "referentiel-fournisseurs" / unit / "fournisseurs.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"uo": unit, "fournisseurs": [{"tva": VAT, "siren": SIREN, "iban": IBAN}]}),
            encoding="utf-8",
        )


def _ubl(number: str, *, changes: dict[str, str] | None = None) -> bytes:
    values = {
        "date": "2026-03-01",
        "due": "2026-04-01",
        "tva": "20.00",
        "ttc": "120.00",
        "siren": SIREN,
        "siret": SIRET,
        "vat": VAT,
        "iban": IBAN,
        **(changes or {}),
    }
    return f"""<?xml version="1.0"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
 xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
 xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2">
 <cbc:ID>{escape(number)}</cbc:ID><cbc:IssueDate>{values["date"]}</cbc:IssueDate>
 <cbc:DueDate>{values["due"]}</cbc:DueDate><cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>
 <cac:AccountingSupplierParty><cac:Party>
  <cac:PartyLegalEntity><cbc:RegistrationName>Fournitures du Canal</cbc:RegistrationName>
   <cbc:CompanyID schemeID="0002">{values["siren"]}</cbc:CompanyID>
   <cbc:CompanyID schemeID="0009">{values["siret"]}</cbc:CompanyID>
  </cac:PartyLegalEntity>
  <cac:PartyTaxScheme><cbc:CompanyID>{values["vat"]}</cbc:CompanyID></cac:PartyTaxScheme>
 </cac:Party></cac:AccountingSupplierParty>
 <cac:PaymentMeans><cac:PayeeFinancialAccount><cbc:ID>{values["iban"]}</cbc:ID>
 </cac:PayeeFinancialAccount></cac:PaymentMeans>
 <cac:TaxTotal><cbc:TaxAmount>{values["tva"]}</cbc:TaxAmount></cac:TaxTotal>
 <cac:LegalMonetaryTotal><cbc:TaxExclusiveAmount>100.00</cbc:TaxExclusiveAmount>
  <cbc:TaxInclusiveAmount>{values["ttc"]}</cbc:TaxInclusiveAmount></cac:LegalMonetaryTotal>
</Invoice>""".encode()


@given(parsers.parse('une facture fournisseur "{number}" conforme'))
def conforme(monde: Monde, number: str) -> None:
    _drop(monde, "facture.xml", _ubl(number))


@given("une facture électronique du fournisseur de démonstration allemand dans son unité")
def facture_allemande(monde: Monde) -> None:
    changes = {"vat": "DE827446238", "siren": "", "siret": "", "iban": "DE74999446252340247605"}
    _drop(monde, "rechnung.xml", _ubl("R-42", changes=changes), GERMAN_UNIT)


@given(parsers.parse('une facture fournisseur "{number}" avec "{defaut}"'))
def avec_defaut(monde: Monde, number: str, defaut: str) -> None:
    changes = {
        "un écart de deux cents": {"ttc": "120.02"},
        "un écart d'un cent": {"ttc": "120.01"},
        "un SIRET invalide": {"siret": "65583042000008"},
        "une TVA invalide": {"vat": "FR71655830420"},
        "un IBAN invalide": {"iban": IBAN[:-1] + "0"},
        "une date future": {"date": "2099-01-01", "due": "2099-02-01"},
        "une échéance passée": {"due": "2026-02-01"},
        "un fournisseur inconnu": {"vat": "DE297331733", "siren": "", "siret": ""},
        "un autre IBAN valide": {"iban": NEW_IBAN},
    }
    _drop(monde, "facture.xml", _ubl(number, changes=changes[defaut]))


def _runs(monde: Monde) -> list[dict[str, Any]]:
    starts = [event for event in _events(monde) if event.action == "workflow.start"]
    store = sqlite_store(monde.pack_dir / WORKFLOW_STORE)
    try:
        runs = []
        for event in starts:
            checkpoint = store.saver.get_tuple({"configurable": {"thread_id": event.resource}})
            assert checkpoint is not None
            runs.append(dict(checkpoint.checkpoint["channel_values"]))
        return runs
    finally:
        store.close()


@then("la facture est en attente de validation avec ses contrôles")
def attente_validation(monde: Monde) -> None:
    [run] = _runs(monde)
    assert run["next"] == "attente_validation"
    assert run["data"]["bilan_controles"] == "conforme"
    assert not any(event.action == "llm.complete" for event in _events(monde))


@then("les totaux, les identifiants, l'IBAN, la date et les doublons sont conformes")
def controles_conformes(monde: Monde) -> None:
    [run] = _runs(monde)
    assert {check["code"] for check in run["data"]["controles"]} == CHECKS
    assert {check["statut"] for check in run["data"]["controles"]} == {"conforme"}


@then("le contrôle SIREN et SIRET est sans objet")
def siren_sans_objet(monde: Monde) -> None:
    [run] = _runs(monde)
    checks = {check["code"]: check["statut"] for check in run["data"]["controles"]}
    assert checks.pop("format_siren") == "non_applicable"
    assert set(checks.values()) == {"conforme"}


@then("la facture est en attente de revue des contrôles")
def attente_revue(monde: Monde) -> None:
    [run] = _runs(monde)
    assert run["next"] == "attente_revue_controles"


@then(parsers.parse('le contrôle "{controle}" a le motif "{motif}"'))
def anomalie(monde: Monde, controle: str, motif: str) -> None:
    [run] = _runs(monde)
    check = next(c for c in run["data"]["controles"] if c["code"] == controle)
    assert (check["statut"], check["motif"]) == ("anomalie", motif)


@then(parsers.parse('la revue obligatoire contient "{revue}"'))
def revue_obligatoire(monde: Monde, revue: str) -> None:
    [run] = _runs(monde)
    assert revue in run["data"]["revues"]


@when("on relève une copie identique de la facture")
def copie_identique(monde: Monde) -> None:
    _drop(monde, "copie.xml", (monde.folders[UNIT] / "traites/facture.xml").read_bytes())
    ingestion.releve(monde, UNIT)


@then("la copie est reconnue en double par l'ingestion")
def copie_reconnue(monde: Monde) -> None:
    assert len(_runs(monde)) == 1
    assert any(event.action == "documents.ingestion.doublon" for event in _events(monde))


@when("on relève un autre fichier pour la même opération")
def autre_fichier(monde: Monde) -> None:
    _drop(monde, "duplicata.xml", _ubl(" f 42 ", changes={"ttc": "120.0"}))
    ingestion.releve(monde, UNIT)


@then("le duplicata est en attente de revue avec la référence de la première facture")
def duplicata(monde: Monde) -> None:
    first, second = _runs(monde)
    assert first["next"] == "attente_validation"
    assert second["next"] == "attente_revue_controles"
    checks = {c["code"]: c for c in second["data"]["controles"]}
    assert checks["doublon"]["motif"] == "doublon_probable"
    assert checks["doublon"]["reference"] == first["inputs"]["empreinte"]
    assert "doublon_probable" in second["data"]["revues"]


@when("on relève la même facture dans la BU Équipements")
def facture_soeur(monde: Monde) -> None:
    _drop(monde, "facture.xml", _ubl("F-42"), OTHER_UNIT)
    ingestion.releve(monde, OTHER_UNIT)


@then("aucune facture n'est rapprochée d'une autre unité")
def unites_isolees(monde: Monde) -> None:
    runs = _runs(monde)
    assert {run["org_unit"] for run in runs} == {UNIT, OTHER_UNIT}
    for run in runs:
        assert run["next"] == "attente_validation"
        assert "doublon_probable" not in run["data"]["revues"]
