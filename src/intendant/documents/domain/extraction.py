"""Rattachement des valeurs extraites aux preuves du document d'origine."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from intendant.documents.domain.einvoice import visual_forms
from intendant.documents.domain.supplier_memory import SupplierHint

Box = tuple[float, float, float, float]
Locate = Callable[[int, str], tuple[Box, ...]]

_MAX_CITATIONS = 8
_MAX_QUOTE = 500
_DECIMAL = re.compile(r"[+-]?(?:0|[1-9][0-9]*)(?:[.][0-9]+)?")
_NUMBER = re.compile(r"(?<![\w.,+-])[+-]?\d+(?:(?:[.,]| (?=\d{3}(?!\d)))\d+)*(?![\w.,])")
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_IBAN = re.compile(r"[a-z]{2}[0-9]{2}[a-z0-9]{11,30}")
_CURRENCIES = {"EUR": "€", "GBP": "£"}


@dataclass(frozen=True, slots=True)
class ExtractionContext:
    known_fields: tuple[str, ...] | None = None
    first_page: int | None = None
    supplier_hints: tuple[SupplierHint, ...] = ()


DEFAULT_EXTRACTION_CONTEXT = ExtractionContext()


def verified_fields(
    fields: Mapping[str, Any], proofs: Mapping[str, Any], locate: Locate, *, pixels: bool = False
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Retient un champ si chacune de ses valeurs a au moins une preuve localisable.

    Parcours O(N) des valeurs et des citations (bornées par valeur), hors coût de recherche
    dans le PDF et vérification des textes cités. Les chemins utilisent les noms du schéma
    et les indices des listes. Une collection partiellement prouvée est écartée en bloc.
    """
    retained: dict[str, Any] = {}
    evidence: dict[str, Any] = {}
    for name, value in fields.items():
        field_evidence = _field_evidence(value, name, proofs, locate)
        if field_evidence:
            if pixels:
                for proof in field_evidence.values():
                    for zone in proof["zones"]:
                        zone["unite"] = "px"
            retained[name] = value
            evidence.update(field_evidence)
    return retained, evidence


def xml_proofs(
    fields: Mapping[str, Any], pages: tuple[str, ...] = (), locate: Locate | None = None
) -> dict[str, Any]:
    """Conserve l'origine XML. Une position visuelle exige une correspondance unique."""
    proofs: dict[str, Any] = {}
    for name, value in fields.items():
        for path, leaf in field_leaves(value, name):
            zones = []
            if path == name and isinstance(leaf, str) and locate and len(leaf) <= _MAX_QUOTE:
                zones = _xml_zones(name, leaf, pages, locate)
            proofs[path] = {"origine": "xml", "zones": zones}
    return proofs


def _xml_zones(
    name: str, value: str, pages: tuple[str, ...], locate: Locate
) -> list[dict[str, Any]]:
    found: set[tuple[int, tuple[Box, ...]]] = set()
    for form in visual_forms(name, value):
        for number, page in enumerate(pages, 1):
            # Les lecteurs refusent les citations ambiguës dans une page. Ce filtre
            # évite de relancer une recherche pour un champ déjà ambigu dans le texte.
            if page.count(form) > 1:
                return []
            if form in page and (boxes := locate(number, form)):
                found.add((number, boxes))
                if len(found) > 1:
                    return []
    return [{"page": page, "boite": list(box)} for page, boxes in found for box in boxes]


def _field_evidence(
    value: Any, path: str, proofs: Mapping[str, Any], locate: Locate
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for leaf_path, leaf_value in field_leaves(value, path):
        evidence = _evidence(leaf_value, proofs.get(leaf_path), locate)
        if evidence is None:
            return {}
        result[leaf_path] = evidence
    return result


def field_leaves(value: Any, path: str) -> Iterator[tuple[str, Any]]:
    if isinstance(value, dict) and value:
        for name, child in value.items():
            yield from field_leaves(child, f"{path}.{name}")
    elif isinstance(value, list) and value:
        for index, child in enumerate(value):
            yield from field_leaves(child, f"{path}.{index}")
    else:
        yield path, value


def _evidence(value: Any, proof: Any, locate: Locate) -> dict[str, Any] | None:
    if not isinstance(proof, dict):
        return None
    confidence, citations = proof.get("confiance"), proof.get("citations")
    if (
        not isinstance(confidence, (int, float))
        or isinstance(confidence, bool)
        or not 0 <= confidence <= 1
    ):
        return None
    if not isinstance(citations, list) or not 1 <= len(citations) <= _MAX_CITATIONS:
        return None
    zones = [zone for citation in citations for zone in _zones(value, citation, locate)]
    return {"confiance": confidence, "zones": zones} if zones else None


def _zones(value: Any, citation: Any, locate: Locate) -> Iterator[dict[str, Any]]:
    if not isinstance(citation, dict):
        return
    page, quote = citation.get("page"), citation.get("texte")
    if type(page) is not int or page < 1:
        return
    if (
        not isinstance(quote, str)
        or not quote.strip()
        or len(quote) > _MAX_QUOTE
        or "\x00" in quote
    ):
        return
    if corroborates(value, quote):
        for box in locate(page, quote):
            yield {"page": page, "boite": list(box)}


def _normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).replace("\u2212", "-").casefold().split())


def _contains(text: str, literal: str) -> bool:
    return bool(literal and re.search(rf"(?<![\w-]){re.escape(literal)}(?![\w-])", text))


def corroborates(value: Any, quote: str) -> bool:
    text = _normalized(quote)
    if type(value) is bool:
        literals = ("oui", "ja", "true") if value else ("non", "nein", "false")
        return any(_contains(text, literal) for literal in literals)
    if isinstance(value, (str, int, float)):
        literal = _normalized(str(value))
        if _DECIMAL.fullmatch(literal):
            return _number_matches(literal, text)
        if isinstance(value, str):
            return _text_matches(value, literal, text)
    return False


def _text_matches(value: str, literal: str, text: str) -> bool:
    if _contains(text, literal) or _CURRENCIES.get(value, "\x00") in text:
        return True
    if _IBAN.fullmatch(literal):
        spaced = " *".join(literal)
        return bool(re.search(rf"(?<![\w-]){spaced}(?![\w-])", text))
    return _date_matches(literal, text)


def _date_matches(literal: str, text: str) -> bool:
    if not _ISO_DATE.fullmatch(literal):
        return False
    try:
        day = date.fromisoformat(literal)
    except ValueError:
        return False
    formats = (f"{day.day:02}/{day.month:02}/{day.year}", f"{day.day:02}.{day.month:02}.{day.year}")
    return any(_contains(text, candidate) for candidate in formats)


def _number_matches(literal: str, text: str) -> bool:
    """Compare les nombres complets, après normalisation des séparateurs FR, DE et ISO."""
    expected = Decimal(literal)
    for match in _NUMBER.finditer(text):
        for number in _decimal_forms(match.group()):
            if _DECIMAL.fullmatch(number) and Decimal(number) == expected:
                return True
    return False


def _decimal_forms(token: str) -> Iterator[str]:
    for group, decimal in ((" ", ","), (".", ","), (",", "."), (" ", ".")):
        integer, separator, fraction = token.partition(decimal)
        if group in integer and not re.fullmatch(
            rf"[+-]?\d{{1,3}}(?:{re.escape(group)}\d{{3}})+", integer
        ):
            continue
        yield integer.replace(group, "") + ("." + fraction if separator else "")
