"""Factures électroniques EN 16931 : CII, Factur-X, UBL et XRechnung (bibliothèque factur-x).

Le XML est validé contre son schéma XSD à chaque génération ; la validation complète
(Schematron EN 16931 et XRechnung) est faite en CI par le validateur officiel KoSIT
(`scripts/valider-factures-electroniques.sh`).

Factur-X horodate le PDF et ses métadonnées XMP à l'heure courante : pour garder des
fichiers identiques d'une génération à l'autre, l'horodatage est fixé à la date de la
facture pendant l'assemblage (fonctions internes de factur-x 7.x, version figée).
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import facturx.facturx as facturx_internals
from facturx import generate_from_binary, generate_xml
from lxml import etree

from intendant.demo.domain.documents import (
    CURRENCY,
    BusinessDocument,
    DocumentKind,
    ElectronicFormat,
    money,
)
from intendant.demo.domain.identifiers import fictitious_phone
from intendant.demo.domain.model import Party

XRECHNUNG_ID = "urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0"
PEPPOL_BILLING = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"
_INVOICE_TYPE = {DocumentKind.INVOICE: "380", DocumentKind.CREDIT_NOTE: "381"}
_CREDIT_TRANSFER = "58"
_STANDARD_RATE = "S"
_SIREN_SCHEME = "0002"
_EMAIL_SCHEME = "EM"
_CONTACT = {"FR": "Service comptabilité", "DE": "Buchhaltung"}
_LANG = {"fr": "fr-FR", "de": "de-DE"}


def electronic_xml(document: BusinessDocument) -> bytes:
    """XML EN 16931 du format électronique du document, validé contre son schéma XSD."""
    electronic_format = document.electronic_format
    if electronic_format is None or document.kind is DocumentKind.ORDER:
        raise ValueError(f"{document.number} n'a pas de format électronique")
    flavor = "ubl-2.1" if electronic_format in _UBL else "factur-x"
    xml: bytes = generate_xml(
        _data(document), flavor=flavor, level="en16931", check_xsd=True, check_schematron=False
    )
    if electronic_format is ElectronicFormat.XRECHNUNG:
        xml = _with_customization(xml, XRECHNUNG_ID)
    return xml


def factur_x(pdf: bytes, document: BusinessDocument) -> bytes:
    """PDF Factur-X : le PDF lisible avec le XML CII embarqué."""
    with _fixed_timestamp(document.issue_date):
        result: bytes = generate_from_binary(
            pdf,
            electronic_xml(document),
            flavor="factur-x",
            level="en16931",
            check_xsd=True,
            lang=_LANG[document.language],
        )
    return result


_UBL = frozenset({ElectronicFormat.UBL, ElectronicFormat.XRECHNUNG})


@contextmanager
def _fixed_timestamp(day: dt.date) -> Iterator[None]:
    pdf_stamp = day.strftime("D:%Y%m%d000000+00'00'")
    xmp_stamp = day.strftime("%Y-%m-%dT00:00:00+00:00")
    saved = (facturx_internals._get_pdf_timestamp, facturx_internals._get_metadata_timestamp)
    facturx_internals._get_pdf_timestamp = lambda date=None: pdf_stamp  # noqa: ARG005 - même signature que l'original
    facturx_internals._get_metadata_timestamp = lambda: xmp_stamp
    try:
        yield
    finally:
        facturx_internals._get_pdf_timestamp, facturx_internals._get_metadata_timestamp = saved


def _with_customization(xml: bytes, customization: str) -> bytes:
    """Identifiant de spécification (BT-24) de la CIUS XRechnung, absent de factur-x."""
    root = etree.fromstring(xml)
    for element in root.iter("{*}CustomizationID"):
        element.text = customization
    return bytes(etree.tostring(root, xml_declaration=True, encoding="UTF-8"))


def _data(document: BusinessDocument) -> dict[str, Any]:
    """Termes métier EN 16931 (BT/BG) attendus par factur-x ; montants en texte."""
    data: dict[str, Any] = {
        "BT-1": document.number,
        "BT-2": document.issue_date,
        "BT-3": _INVOICE_TYPE[document.kind],
        "BT-5": CURRENCY,
        "BT-9": document.due_date,
        "BT-10": document.order_number,
        "BT-13": document.order_number,
        "BT-23": PEPPOL_BILLING,
        "BT-72": document.issue_date,
        "BG-4": _seller(document.seller),
        "BG-7": _buyer(document.buyer),
        "BT-81": _CREDIT_TRANSFER,
        "BT-84": document.seller.iban,
        "BG-23": [
            {
                "BT-116": str(document.net_total),
                "BT-117": str(document.vat_total),
                "BT-118": _STANDARD_RATE,
                "BT-119": str(document.vat_rate),
            }
        ],
        "BT-106": str(document.net_total),
        "BT-109": str(document.net_total),
        "BT-110": str(document.vat_total),
        "BT-112": str(document.gross_total),
        "BT-115": str(document.gross_total),
        "BG-25": [
            {
                "BT-126": str(number),
                "BT-129": str(line.quantity),
                "BT-130": _unit_code(line.unit),
                "BT-131": str(line.net),
                "BT-146": str(money(line.unit_price)),
                "BT-151": _STANDARD_RATE,
                "BT-152": str(document.vat_rate),
                "BT-153": line.label,
                "BT-155": line.sku,
            }
            for number, line in enumerate(document.lines, start=1)
        ],
    }
    if document.invoice_number:
        data["BG-3"] = [{"BT-25": document.invoice_number}]
    return data


def _unit_code(unit: str) -> str:
    """Codes d'unité UN/ECE recommandation 20."""
    return {"PCE": "C62", "L": "LTR", "KG": "KGM", "H": "HUR"}[unit]


def _seller(party: Party) -> dict[str, Any]:
    seller = _buyer(party)
    seller["contacts"] = [
        {
            "name": _CONTACT[party.country],
            "phone": fictitious_phone(party.country, int(party.id.rsplit("-", 1)[1])),
            "email": party.email,
        }
    ]
    if party.siren:
        seller["legal_identifier"] = party.siren
        seller["legal_identifier_schemeid"] = _SIREN_SCHEME
    return seller


def _buyer(party: Party) -> dict[str, Any]:
    return {
        "name": party.name,
        "vat_identifier": party.vat_number,
        "addr_l1": party.street,
        "postcode": party.postal_code,
        "city": party.city,
        "country_code": party.country,
        "einvoicing_addr": party.email,
        "einvoicing_addr_schemeid": _EMAIL_SCHEME,
    }
