"""Fiches de tiers fictifs (fournisseurs, clients, entités) : adresse et identifiants."""

from __future__ import annotations

import random

from intendant.demo.domain import vocabulary as vocab
from intendant.demo.domain.identifiers import (
    de_iban,
    de_vat_number,
    fr_iban,
    fr_vat_number,
    siren,
)
from intendant.demo.domain.model import Party

LANGUAGE = {"FR": "fr", "DE": "de"}


def new_party(  # noqa: PLR0913 - attributs propres à chaque tiers, tous nommés
    *, party_id: str, name: str, country: str, entity: str, email: str, rng: random.Random
) -> Party:
    """Adresse dans une ville du pays, SIREN pour la France, TVA et IBAN à clés valides."""
    language = LANGUAGE[country]
    postal_code, city = rng.choice(vocab.CITIES[language])
    siren_number = siren(rng) if country == "FR" else None
    return Party(
        id=party_id,
        name=name,
        country=country,
        entity=entity,
        street=f"{rng.randint(1, 180)} {rng.choice(vocab.STREETS[language])}",
        postal_code=postal_code,
        city=city,
        email=email,
        vat_number=fr_vat_number(siren_number) if siren_number else de_vat_number(rng),
        siren=siren_number,
        iban=fr_iban(rng) if country == "FR" else de_iban(rng),
    )


def unique_company_name(language: str, rng: random.Random, taken: set[str]) -> str:
    while True:
        family = rng.choice(vocab.LAST_NAMES[language])
        word = rng.choice(vocab.COMPANY_WORDS[language])
        form = rng.choice(vocab.LEGAL_FORMS[language])
        name = f"{word} {family} {form}" if language == "fr" else f"{family} {word} {form}"
        if name not in taken:
            taken.add(name)
            return name
