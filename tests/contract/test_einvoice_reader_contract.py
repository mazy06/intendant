"""Lecteur de factures électroniques : précision sur le jeu du générateur, XML piégés."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pypdf
import pytest

from intendant.bootstrap.services import build_demo_generator
from intendant.demo.domain.documents import DefectKind
from intendant.documents.domain.einvoice import EInvoiceFormat, UnsafeXmlError
from intendant.documents.infrastructure.einvoice import MAX_XML_BYTES, XmlElectronicInvoiceReader

pytestmark = pytest.mark.contract

READER = XmlElectronicInvoiceReader()
CII_HEAD = (
    b'<rsm:CrossIndustryInvoice xmlns:rsm="urn:un:unece:uncefact:data:standard:'
    b'CrossIndustryInvoice:100" xmlns:ram="urn:un:unece:uncefact:data:standard:'
    b'ReusableAggregateBusinessInformationEntity:100">'
)


@pytest.fixture(scope="module")
def dataset(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Jeu `eti-standard` sans défaut : les quatre formats, factures et avoirs."""
    out = tmp_path_factory.mktemp("demo")
    build_demo_generator().execute("eti-standard", 42, out, {k.value: 0 for k in DefectKind})
    return out


def _truths(dataset: Path) -> list[dict[str, Any]]:
    lines = (dataset / "verite-terrain/documents.jsonl").read_text().splitlines()
    return [doc for doc in map(json.loads, lines) if doc["format"] != "pdf"]


def _flat(fields: dict[str, Any]) -> dict[str, str]:
    flat = {name: value for name, value in fields.items() if name != "lignes"}
    for index, line in enumerate(fields.get("lignes", [])):
        flat |= {f"lignes[{index}].{name}": value for name, value in line.items()}
    return flat


def test_every_field_of_every_generated_einvoice_is_exact(dataset: Path) -> None:
    truths = _truths(dataset)
    formats = set()
    wrong = []
    for truth in truths:
        invoice = READER.read((dataset / (truth["xml"] or truth["fichier"])).read_bytes())
        assert invoice is not None, truth["id"]
        assert (invoice.format.value, invoice.canonical) == (truth["format"], truth["type"])
        formats.add(invoice.format)
        got = _flat(dict(invoice.fields))
        wrong += [
            (truth["id"], f["nom"]) for f in truth["champs"] if got.get(f["nom"]) != f["valeur"]
        ]

    assert formats == set(EInvoiceFormat)
    assert not wrong


def test_a_plain_pdf_is_not_an_einvoice(dataset: Path) -> None:
    lines = (dataset / "verite-terrain/documents.jsonl").read_text().splitlines()
    plain = next(doc for doc in map(json.loads, lines) if doc["format"] == "pdf")

    assert READER.read((dataset / plain["fichier"]).read_bytes()) is None


@pytest.mark.parametrize(
    "content",
    [
        b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
        + CII_HEAD
        + b"&x;</rsm:CrossIndustryInvoice>",
        b'<!DOCTYPE r [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]>'
        + CII_HEAD
        + b"&b;</rsm:CrossIndustryInvoice>",
        b'<!DOCTYPE r SYSTEM "http://exemple.test/x.dtd">'
        + CII_HEAD
        + b"</rsm:CrossIndustryInvoice>",
        (
            '<?xml version="1.0" encoding="UTF-16"?>'
            '<!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]><r>&x;</r>'
        ).encode("utf-16"),
    ],
    ids=["xxe", "expansion", "dtd-externe", "utf-16"],
)
def test_a_trapped_xml_is_refused_before_reading(content: bytes) -> None:
    with pytest.raises(UnsafeXmlError):
        READER.read(content)


def test_an_oversized_xml_is_refused() -> None:
    with pytest.raises(UnsafeXmlError, match="au-delà"):
        READER.read(CII_HEAD + b" " * MAX_XML_BYTES + b"</rsm:CrossIndustryInvoice>")


@pytest.mark.parametrize(
    "content", [b"<facture><numero>1</numero></facture>", b"<pas du xml", b"texte libre"]
)
def test_an_unknown_or_broken_xml_is_not_an_einvoice(content: bytes) -> None:
    assert READER.read(content) is None


def _pdf_with(name: str, data: bytes) -> bytes:
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.add_attachment(name, data)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def test_only_the_declared_attachment_of_a_pdf_is_read(dataset: Path) -> None:
    cii = next(t for t in _truths(dataset) if t["format"] == "cii")
    xml = (dataset / cii["xml"]).read_bytes()

    assert READER.read(_pdf_with("autre.xml", xml)) is None
    invoice = READER.read(_pdf_with("factur-x.xml", xml))
    assert invoice is not None
    assert invoice.format is EInvoiceFormat.FACTUR_X


def test_a_trapped_attachment_is_refused() -> None:
    trapped = b'<!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]><r>&x;</r>'

    with pytest.raises(UnsafeXmlError):
        READER.read(_pdf_with("factur-x.xml", trapped))
