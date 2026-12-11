"""Adaptateur `ElectronicInvoiceReader` : CII, UBL, XRechnung et Factur-X, sans LLM.

Sécurité : le XML est refusé s'il déclare une DTD ou des entités, s'il dépasse la borne,
et l'analyseur n'en résout ni n'en charge aucune (pas de XXE, pas d'expansion d'entités,
pas de réseau). D'un PDF, seule la pièce jointe déclarée Factur-X/ZUGFeRD/XRechnung est
lue.
"""

from __future__ import annotations

import io
import re
from collections.abc import Callable
from typing import Any

from lxml import etree
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from intendant.documents.domain.einvoice import (
    EInvoiceFormat,
    ElectronicInvoice,
    UnsafeXmlError,
    canonical_type,
)
from intendant.documents.domain.ingestion import Mime, detect_mime

MAX_XML_BYTES = 5 * 1024 * 1024
EMBEDDED_NAMES = frozenset({"factur-x.xml", "zugferd-invoice.xml", "xrechnung.xml"})
_UNSAFE = re.compile(rb"<!\s*(DOCTYPE|ENTITY)", re.IGNORECASE)
_PARSER = etree.XMLParser(
    resolve_entities=False,
    no_network=True,
    load_dtd=False,
    dtd_validation=False,
    huge_tree=False,
    remove_pis=True,
)

CII = {
    "rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
    "udt": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100",
}
UBL = {
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
}
_UBL_ROOTS = {
    "{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}Invoice": "Invoice",
    "{urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2}CreditNote": "CreditNote",
}
_CII_ROOT = f"{{{CII['rsm']}}}CrossIndustryInvoice"
_CII_DATE_LENGTH = 8  # format 102 : AAAAMMJJ

_AGREEMENT = "rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeAgreement"
_SETTLEMENT = "rsm:SupplyChainTradeTransaction/ram:ApplicableHeaderTradeSettlement"
_SUMMATION = f"{_SETTLEMENT}/ram:SpecifiedTradeSettlementHeaderMonetarySummation"
_TERMS = f"{_SETTLEMENT}/ram:SpecifiedTradePaymentTerms"
_PAYMENT = f"{_SETTLEMENT}/ram:SpecifiedTradeSettlementPaymentMeans"
_SELLER = f"{_AGREEMENT}/ram:SellerTradeParty"
_BUYER = f"{_AGREEMENT}/ram:BuyerTradeParty"
_VAT_ID = "ram:SpecifiedTaxRegistration/ram:ID[@schemeID='VA']"
_CII_FIELDS = {
    "numero": "rsm:ExchangedDocument/ram:ID",
    "date": "rsm:ExchangedDocument/ram:IssueDateTime/udt:DateTimeString",
    "echeance": f"{_TERMS}/ram:DueDateDateTime/udt:DateTimeString",
    "commande": f"{_AGREEMENT}/ram:BuyerOrderReferencedDocument/ram:IssuerAssignedID",
    "facture_origine": f"{_SETTLEMENT}/ram:InvoiceReferencedDocument/ram:IssuerAssignedID",
    "fournisseur_nom": f"{_SELLER}/ram:Name",
    "fournisseur_tva": f"{_SELLER}/{_VAT_ID}",
    "fournisseur_siren": f"{_SELLER}/ram:SpecifiedLegalOrganization/ram:ID[@schemeID='0002']",
    "fournisseur_siret": f"{_SELLER}/ram:SpecifiedLegalOrganization/ram:ID[@schemeID='0009']",
    "fournisseur_iban": f"{_PAYMENT}/ram:PayeePartyCreditorFinancialAccount/ram:IBANID",
    "client_nom": f"{_BUYER}/ram:Name",
    "client_tva": f"{_BUYER}/{_VAT_ID}",
    "total_ht": f"{_SUMMATION}/ram:TaxBasisTotalAmount",
    "total_tva": f"{_SUMMATION}/ram:TaxTotalAmount",
    "total_ttc": f"{_SUMMATION}/ram:GrandTotalAmount",
    "devise": f"{_SETTLEMENT}/ram:InvoiceCurrencyCode",
}
_LINE_SUM = "ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeSettlementLineMonetarySummation"
_CII_LINE = {
    "reference": "ram:SpecifiedTradeProduct/ram:SellerAssignedID",
    "designation": "ram:SpecifiedTradeProduct/ram:Name",
    "quantite": "ram:SpecifiedLineTradeDelivery/ram:BilledQuantity",
    "prix_unitaire": (
        "ram:SpecifiedLineTradeAgreement/ram:NetPriceProductTradePrice/ram:ChargeAmount"
    ),
    "montant_ht": f"{_LINE_SUM}/ram:LineTotalAmount",
}

_SUPPLIER = "cac:AccountingSupplierParty/cac:Party"
_CUSTOMER = "cac:AccountingCustomerParty/cac:Party"
_TOTALS = "cac:LegalMonetaryTotal"
_UBL_FIELDS = {
    "numero": "cbc:ID",
    "date": "cbc:IssueDate",
    "echeance": "cbc:DueDate|cac:PaymentMeans/cbc:PaymentDueDate",
    "commande": "cac:OrderReference/cbc:ID",
    "facture_origine": "cac:BillingReference/cac:InvoiceDocumentReference/cbc:ID",
    "fournisseur_nom": f"{_SUPPLIER}/cac:PartyLegalEntity/cbc:RegistrationName",
    "fournisseur_tva": f"{_SUPPLIER}/cac:PartyTaxScheme/cbc:CompanyID",
    "fournisseur_siren": f"{_SUPPLIER}/cac:PartyLegalEntity/cbc:CompanyID[@schemeID='0002']",
    "fournisseur_siret": f"{_SUPPLIER}/cac:PartyLegalEntity/cbc:CompanyID[@schemeID='0009']",
    "fournisseur_iban": "cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:ID",
    "client_nom": f"{_CUSTOMER}/cac:PartyLegalEntity/cbc:RegistrationName",
    "client_tva": f"{_CUSTOMER}/cac:PartyTaxScheme/cbc:CompanyID",
    "total_ht": f"{_TOTALS}/cbc:TaxExclusiveAmount",
    "total_tva": "cac:TaxTotal/cbc:TaxAmount",
    "total_ttc": f"{_TOTALS}/cbc:TaxInclusiveAmount",
    "devise": "cbc:DocumentCurrencyCode",
}
_UBL_LINE = {
    "reference": "cac:Item/cac:SellersItemIdentification/cbc:ID",
    "designation": "cac:Item/cbc:Name",
    "quantite": "cbc:InvoicedQuantity|cbc:CreditedQuantity",
    "prix_unitaire": "cac:Price/cbc:PriceAmount",
    "montant_ht": "cbc:LineExtensionAmount",
}


class XmlElectronicInvoiceReader:
    """Lit un document admis ; `None` s'il n'est pas une facture électronique connue."""

    def read(self, content: bytes) -> ElectronicInvoice | None:
        mime = detect_mime(content)
        if mime is Mime.PDF:
            return self._embedded(content)
        if mime is not None and mime.is_image:
            return None
        root = _parse(content)
        return None if root is None else _invoice(root)

    def _embedded(self, pdf: bytes) -> ElectronicInvoice | None:
        try:
            attachments = (
                attachment
                for attachment in PdfReader(io.BytesIO(pdf)).attachment_list
                if attachment.name.lower() in EMBEDDED_NAMES
            )
            for index, attachment in enumerate(attachments):
                root = _parse(attachment.content)
                invoice = None if root is None else _invoice(root)
                if invoice is not None and invoice.format is not EInvoiceFormat.UBL:
                    unique = index == 0 and next(attachments, None) is None
                    return ElectronicInvoice(
                        EInvoiceFormat.FACTUR_X,
                        invoice.canonical,
                        invoice.fields,
                        invoice.supplier_vat if unique else None,
                    )
        except (PyPdfError, ValueError, KeyError, TypeError) as error:
            if isinstance(error, UnsafeXmlError):
                raise
            return None  # PDF illisible : il ira en extraction
        return None


def _parse(content: bytes) -> etree._Element | None:
    """Arbre XML, ou `None` si le contenu n'est pas du XML bien formé. Lève
    `UnsafeXmlError` si une DTD ou une entité est déclarée, ou si la borne est dépassée."""
    if len(content) > MAX_XML_BYTES:
        raise UnsafeXmlError(f"XML au-delà de {MAX_XML_BYTES} octets")
    if _UNSAFE.search(content):
        raise UnsafeXmlError("XML non sûr : DTD ou entité déclarée")
    try:
        root = etree.fromstring(content, _PARSER)
    except etree.XMLSyntaxError:
        return None
    docinfo = root.getroottree().docinfo
    if docinfo.doctype or docinfo.internalDTD is not None or docinfo.externalDTD is not None:
        raise UnsafeXmlError("XML non sûr : DTD déclarée")
    return root


def _invoice(root: etree._Element) -> ElectronicInvoice | None:
    if root.tag == _CII_ROOT:
        return _cii(root)
    if root.tag in _UBL_ROOTS:
        return _ubl(root, _UBL_ROOTS[root.tag])
    return None


def _cii(root: etree._Element) -> ElectronicInvoice:
    find = _finder(root, CII)
    fields: dict[str, Any] = {name: find(path) for name, path in _CII_FIELDS.items()}
    for name in ("date", "echeance"):
        fields[name] = _iso(fields[name])
    fields["taux_tva"] = _single(
        root, f"{_SETTLEMENT}/ram:ApplicableTradeTax/ram:RateApplicablePercent", CII
    )
    fields["lignes"] = _lines(
        root, "rsm:SupplyChainTradeTransaction/ram:IncludedSupplyChainTradeLineItem", _CII_LINE, CII
    )
    guideline = (
        find("rsm:ExchangedDocumentContext/ram:GuidelineSpecifiedDocumentContextParameter/ram:ID")
        or ""
    )
    kind = EInvoiceFormat.XRECHNUNG if "xrechnung" in guideline else EInvoiceFormat.CII
    return ElectronicInvoice(
        kind,
        canonical_type(find("rsm:ExchangedDocument/ram:TypeCode") or ""),
        _present(fields),
        _seller_vat(root),
    )


def _seller_vat(root: etree._Element) -> str | None:
    sellers = root.xpath(_SELLER, namespaces=CII)
    if isinstance(sellers, list) and len(sellers) == 1 and isinstance(sellers[0], etree._Element):
        return _single(sellers[0], _VAT_ID, CII)
    return None


def _ubl(root: etree._Element, name: str) -> ElectronicInvoice:
    find = _finder(root, UBL)
    fields: dict[str, Any] = {field: find(path) for field, path in _UBL_FIELDS.items()}
    fields["taux_tva"] = _single(
        root, "cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory/cbc:Percent", UBL
    )
    fields["lignes"] = _lines(root, f"cac:{name}Line", _UBL_LINE, UBL)
    customization = find("cbc:CustomizationID") or ""
    kind = EInvoiceFormat.XRECHNUNG if "xrechnung" in customization else EInvoiceFormat.UBL
    code = find(f"cbc:{name}TypeCode") or ("381" if name == "CreditNote" else "380")
    return ElectronicInvoice(kind, canonical_type(code), _present(fields))


def _finder(root: etree._Element, namespaces: dict[str, str]) -> Callable[[str], str | None]:
    def find(path: str) -> str | None:
        found = root.xpath(path, namespaces=namespaces)
        if isinstance(found, list) and found and isinstance(found[0], etree._Element):
            text = found[0].text
            return text.strip() if text and text.strip() else None
        return None

    return find


def _single(root: etree._Element, path: str, namespaces: dict[str, str]) -> str | None:
    """Valeur commune à tous les nœuds (un seul taux de TVA), sinon `None`."""
    found = root.xpath(path, namespaces=namespaces)
    values = (
        {(node.text or "").strip() for node in found if isinstance(node, etree._Element)}
        if isinstance(found, list)
        else set()
    )
    return values.pop() if len(values) == 1 else None


def _lines(
    root: etree._Element, path: str, fields: dict[str, str], namespaces: dict[str, str]
) -> list[dict[str, str]]:
    nodes = root.xpath(path, namespaces=namespaces)
    if not isinstance(nodes, list):
        return []
    return [
        _present({name: _finder(node, namespaces)(xpath) for name, xpath in fields.items()})
        for node in nodes
        if isinstance(node, etree._Element)
    ]


def _iso(value: str | None) -> str | None:
    """CII format 102 (`AAAAMMJJ`) vers ISO 8601."""
    if value and len(value) == _CII_DATE_LENGTH and value.isdigit():
        return f"{value[:4]}-{value[4:6]}-{value[6:]}"
    return value


def _present(values: dict[str, Any]) -> dict[str, Any]:
    return {name: value for name, value in values.items() if value}
