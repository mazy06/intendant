"""Rejoue le pilote Baitly à partir de factures UBL fictives sur le Compose local."""

from __future__ import annotations

import json
import os
import smtplib
import socket
import socketserver
import ssl
import subprocess
from collections.abc import Iterator, Mapping
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from hashlib import sha256
from http import HTTPStatus
from pathlib import Path
from statistics import median, quantiles
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter
from typing import Annotated, Any
from uuid import uuid4

import httpx
import yaml
from fastapi import FastAPI, Header
from fastapi.testclient import TestClient

from intendant.bootstrap.ingestion import build_document_validation, build_ingestion_services
from intendant.bootstrap.services import build_workflow_services
from intendant.documents.application.ingestion import DOCUMENT_WORKFLOW
from intendant.documents.entrypoints.validation import build_validation_router
from intendant.socle.identite.public import Identity
from intendant.socle.orchestration.domain.run import RunInspection

UNIT = "baitly/comptabilite"
ODOO = "http://odoo:8069"
MAIL = "greenmail"
SUPPLIER = "Hydraulique Michel SA"
VAT = "FR44990086803"
IBAN = "FR7699949374413991045540284"
CHANGED_IBAN = "FR7699982982697594210872848"
QUEUE = "/v1/validations"


class PilotError(RuntimeError):
    """Le résultat du parcours diffère de la recette."""


def require(condition: object, message: str) -> None:
    if not condition:
        raise PilotError(message)


@dataclass(frozen=True)
class Case:
    name: str
    net: str = "100.00"
    tax: str = "20.00"
    gross: str = "120.00"
    iban: str = IBAN
    reason: str | None = None

    def reference(self, batch: str) -> str:
        suffix = "STANDARD" if self.name == "DOUBLON" else self.name
        return f"BAITLY-{batch}-{suffix}"

    def xml(self, reference: str) -> bytes:
        today = datetime.now(UTC).date()
        due = today + timedelta(days=30)
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
 xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
 xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2">
 <!-- Baitly - pièce fictive - scénario {self.name} -->
 <cbc:ID>{reference}</cbc:ID><cbc:IssueDate>{today}</cbc:IssueDate><cbc:DueDate>{due}</cbc:DueDate>
 <cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>
 <cac:AccountingSupplierParty><cac:Party>
  <cac:PartyLegalEntity><cbc:RegistrationName>{SUPPLIER}</cbc:RegistrationName></cac:PartyLegalEntity>
  <cac:PartyTaxScheme><cbc:CompanyID>{VAT}</cbc:CompanyID></cac:PartyTaxScheme>
 </cac:Party></cac:AccountingSupplierParty>
 <cac:PaymentMeans><cac:PayeeFinancialAccount><cbc:ID>{self.iban}</cbc:ID></cac:PayeeFinancialAccount></cac:PaymentMeans>
 <cac:TaxTotal><cbc:TaxAmount>{self.tax}</cbc:TaxAmount></cac:TaxTotal>
 <cac:LegalMonetaryTotal><cbc:TaxExclusiveAmount>{self.net}</cbc:TaxExclusiveAmount>
 <cbc:TaxInclusiveAmount>{self.gross}</cbc:TaxInclusiveAmount></cac:LegalMonetaryTotal>
</Invoice>""".encode()


CASES = (
    Case("STANDARD"),
    Case("DOUBLON", reason="doublon_probable"),
    Case("ECART", gross="122.00", reason="ecart_totaux"),
    Case("IBAN", iban=CHANGED_IBAN, reason="changement_iban"),
    Case("PLAFOND", "900.00", "180.00", "1080.00", reason="montant_hors_plafond"),
)


def _copy(source: socket.socket, destination: socket.socket) -> None:
    with suppress(OSError):
        while chunk := source.recv(65536):
            destination.sendall(chunk)
        destination.shutdown(socket.SHUT_WR)


@contextmanager
def imap_tls(directory: Path) -> Iterator[tuple[int, Path]]:
    certificate, key = directory / "cert.pem", directory / "key.pem"
    subprocess.run(  # noqa: S603 (certificat éphémère pour la seule boucle locale)
        [
            "/usr/bin/openssl",
            "req",
            "-x509",
            "-nodes",
            "-newkey",
            "rsa:2048",
            "-keyout",
            str(key),
            "-out",
            str(certificate),
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
            "-addext",
            "subjectAltName=DNS:localhost",
        ],
        check=True,
        capture_output=True,
        timeout=15,
    )
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(certificate, key)

    class Relay(socketserver.BaseRequestHandler):
        def handle(self) -> None:
            with (
                suppress(OSError),
                tls.wrap_socket(self.request, server_side=True) as client,
                socket.create_connection((MAIL, 3143), timeout=5) as upstream,
            ):
                Thread(target=_copy, args=(client, upstream), daemon=True).start()
                _copy(upstream, client)

    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Relay) as relay:
        thread = Thread(target=relay.serve_forever, daemon=True)
        thread.start()
        try:
            yield relay.server_address[1], certificate
        finally:
            relay.shutdown()
            thread.join()


def write_pack(pack: Path, mailbox: str, port: int, *, drafts: bool) -> None:
    overlay = pack / "overlays/baitly"
    overlay.mkdir(parents=True)
    invoice = {
        "auto_validate_threshold": 0.95,
        "max_auto_amount": 1000,
        "action": "brouillon_erp" if drafts else "aucune",
    }
    source = {
        "kind": "imap",
        "host": "localhost",
        "port": port,
        "tls": "implicite",
        "user": mailbox,
        "password": "env://BAITLY_TEST_MAIL_PASSWORD",
    }
    documents = {
        "auto_validate_threshold": 0.95,
        "max_auto_amount": 1000,
        "types": {"facture": invoice},
        "sources": {"courriel-baitly": source},
    }
    (pack / "pack.yaml").write_text(
        yaml.safe_dump({"schema_version": 1, "defaults": {"products": {"documents": documents}}}),
        encoding="utf-8",
    )
    (overlay / "_entite.yaml").write_text(
        yaml.safe_dump(
            {
                "connectors": {
                    "erp": {
                        "type": "odoo",
                        "endpoint": "env://BAITLY_ODOO_URL",
                        "web_url": "http://localhost:8069",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    (overlay / "comptabilite.yaml").write_text("{}\n", encoding="utf-8")
    suppliers = pack / "referentiel-fournisseurs" / UNIT
    suppliers.mkdir(parents=True)
    (suppliers / "fournisseurs.json").write_text(
        json.dumps({"uo": UNIT, "fournisseurs": [{"tva": VAT, "iban": IBAN}]}),
        encoding="utf-8",
    )


def receive(pack: Path, env: Mapping[str, str], case: Case, ref: str, mailbox: str) -> float:
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = "fournisseur@baitly.test", mailbox, ref
    message.set_content("Facture fictive du pilote Baitly.")
    message.add_attachment(
        case.xml(ref), maintype="application", subtype="xml", filename="facture.xml"
    )
    with smtplib.SMTP(MAIL, 3025, timeout=5) as smtp:
        smtp.send_message(message)
        received = perf_counter()
    services = build_ingestion_services(pack, env)
    try:
        intake = services.ingest.execute(UNIT)
    finally:
        services.close()
    require(not intake.errors and intake.counts("courriel-baitly").get("admis") == 1, str(intake))
    return received


def validation_api(pack: Path, env: Mapping[str, str]) -> TestClient:
    app = FastAPI()

    def identity(pilot_actor: Annotated[str, Header()] = "comptable") -> Identity:
        return Identity(pilot_actor, pilot_actor, frozenset({"comptable"}))

    app.include_router(
        build_validation_router(
            identity,
            lambda: build_workflow_services(pack, env),
            lambda actor: {UNIT} if actor == "comptable" else {"baitly/hors-perimetre"},
            build_document_validation(pack, env),
        )
    )
    return TestClient(app)


def lookup(pack: Path, env: Mapping[str, str], fingerprint: str) -> RunInspection:
    services = build_workflow_services(pack, env)
    try:
        runs = services.inspect_runs(DOCUMENT_WORKFLOW, {UNIT}, 0, 20)
        return next(run for run in runs if run.inputs["empreinte"] == fingerprint)
    finally:
        services.close()


def odoo_moves(erp: httpx.Client, reference: str) -> list[dict[str, Any]]:
    result = erp.post(
        "/json/2/account.move/search_read",
        json={
            "domain": [["ref", "=", reference]],
            "fields": ["id", "state", "amount_total"],
        },
    )
    result.raise_for_status()
    rows = result.json()
    if isinstance(rows, list) and all(isinstance(row, dict) for row in rows):
        return rows
    message = "Odoo a retourné un résultat inattendu."
    raise PilotError(message)


def review(client: TestClient, run: RunInspection, case: Case, reason: str) -> None:
    data = run.data["validation"]
    require(data["statut"] == "en_attente" and reason in data["motifs"], f"{case.name}: {data}")
    url = f"{QUEUE}/{run.run_id}"
    require(
        client.get(url, headers={"pilot-actor": "hors-unite"}).status_code == HTTPStatus.NOT_FOUND,
        "Une unité étrangère a accédé à la pièce",
    )
    if case.name == "PLAFOND":
        response = client.post(
            url + "/decision", json={"version": data["version"], "decision": "valider"}
        )
        response.raise_for_status()


def phase(
    folder: Path,
    env: Mapping[str, str],
    erp: httpx.Client,
    *,
    batch: str,
    drafts: bool,
) -> list[dict[str, Any]]:
    mailbox = f"factures-{batch.lower()}@baitly.test"
    write_pack(folder, mailbox, int(env["BAITLY_IMAP_PORT"]), drafts=drafts)
    evidence = []
    with validation_api(folder, env) as client:
        for case in CASES:
            reference = case.reference(batch)
            received = receive(folder, env, case, reference, mailbox)
            fingerprint = sha256(case.xml(reference)).hexdigest()
            run = lookup(folder, env, fingerprint)
            limit = perf_counter() - received
            if case.reason is None:
                require(
                    run.data["validation"]["statut"] == "automatique", str(run.data["validation"])
                )
            else:
                review(client, run, case, case.reason)
            entries = odoo_moves(erp, reference)
            expected = drafts and case.name in {"STANDARD", "DOUBLON", "PLAFOND"}
            require(len(entries) == int(expected), f"{case.name}: nombre de brouillons incorrect")
            if expected:
                [entry] = entries
                require(
                    entry["state"] == "draft" and float(entry["amount_total"]) == float(case.gross),
                    f"{case.name}: brouillon invalide",
                )
            final = lookup(folder, env, fingerprint).data
            evidence.append(
                {
                    "cas": case.name,
                    "reference": reference,
                    "decision": final["validation"]["statut"],
                    "motifs": run.data["validation"]["motifs"],
                    "action_erp": final.get("action_erp"),
                    "brouillon_odoo": entries[0] if expected else None,
                    "reception_vers_decision_initiale_s": round(limit, 3),
                    "reception_vers_brouillon_s": round(perf_counter() - received, 3)
                    if expected and case.name != "DOUBLON"
                    else None,
                }
            )
    return evidence


def main() -> None:
    batch = uuid4().hex[:8].upper()
    started = perf_counter()
    env = {
        key: value for key, value in os.environ.items() if key.startswith("INTENDANT_ODOO_DRAFT_")
    }
    env.update(
        {
            "BAITLY_ODOO_URL": ODOO,
            "OTEL_SDK_DISABLED": "true",
            "BAITLY_TEST_MAIL_PASSWORD": uuid4().hex,
        }
    )
    with (
        TemporaryDirectory(prefix="baitly-") as directory,
        httpx.Client(
            base_url=ODOO,
            timeout=8,
            trust_env=False,
            headers={
                "Authorization": "Bearer " + env["INTENDANT_ODOO_DRAFT_API_KEY"],
                "X-Odoo-Database": env["INTENDANT_ODOO_DRAFT_DATABASE"],
            },
        ) as erp,
    ):
        root = Path(directory)
        with imap_tls(root) as (port, certificate):
            os.environ["SSL_CERT_FILE"] = str(certificate)
            env["BAITLY_IMAP_PORT"] = str(port)
            observation = phase(root / "observation", env, erp, batch=batch + "O", drafts=False)
            drafts = phase(root / "brouillons", env, erp, batch=batch + "B", drafts=True)
    durations = [
        row["reception_vers_brouillon_s"]
        for row in drafts
        if row["reception_vers_brouillon_s"] is not None
    ]
    print(
        json.dumps(
            {
                "organisation": "Baitly",
                "unite": UNIT,
                "lot": batch,
                "donnees": "fictives",
                "observation": observation,
                "brouillons": drafts,
                "reception_vers_brouillon_mediane_s": median(durations),
                "reception_vers_brouillon_p95_s": quantiles(durations, n=20, method="inclusive")[
                    -1
                ],
                "duree_recette_s": round(perf_counter() - started, 3),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
