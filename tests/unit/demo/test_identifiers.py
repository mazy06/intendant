"""Identifiants fictifs mais valides : les contrôles du produit A (S17) les vérifieront."""

from __future__ import annotations

import random

import pytest
from hypothesis import given
from hypothesis import strategies as st

from intendant.demo.domain.identifiers import (
    de_iban,
    de_vat_number,
    fr_iban,
    fr_vat_number,
    iban_is_valid,
    luhn_is_valid,
    siren,
    user_name_part,
)

pytestmark = pytest.mark.unit


def test_french_vat_number_uses_the_official_key() -> None:
    # Exemple publié par l'administration fiscale : SIREN 404833048 → FR83404833048.
    assert fr_vat_number("404833048") == "FR83404833048"


def test_known_iban_is_valid_and_a_typo_is_not() -> None:
    assert iban_is_valid("FR7630006000011234567890189")
    assert not iban_is_valid("FR7630006000011234567890188")


@given(st.integers(min_value=0, max_value=2**32))
def test_generated_identifiers_are_valid(seed: int) -> None:
    rng = random.Random(seed)  # noqa: S311 (identifiants fictifs, aucun usage de sécurité)
    number = siren(rng)

    assert len(number) == 9
    assert luhn_is_valid(number)
    assert fr_vat_number(number).startswith("FR")
    french, german = fr_iban(rng), de_iban(rng)
    assert iban_is_valid(french)
    assert len(french) == 27
    assert iban_is_valid(german)
    assert len(german) == 22
    assert _de_vat_is_valid(de_vat_number(rng))


@pytest.mark.parametrize(
    ("name", "expected"),
    [("Jürgen", "juergen"), ("Müßig", "muessig"), ("Éloïse", "eloise"), ("Le Gall", "le-gall")],
)
def test_user_name_part_is_ascii(name: str, expected: str) -> None:
    assert user_name_part(name) == expected


def _de_vat_is_valid(number: str) -> bool:
    """ISO 7064 MOD 11,10, algorithme de contrôle du numéro de TVA allemand."""
    digits = number.removeprefix("DE")
    product = 10
    for char in digits[:8]:
        total = (int(char) + product) % 10 or 10
        product = (2 * total) % 11
    return number.startswith("DE") and len(digits) == 9 and (11 - product) % 10 == int(digits[8])
