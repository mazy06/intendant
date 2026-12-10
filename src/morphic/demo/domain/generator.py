"""Génération déterministe du groupe fictif.

Un flux aléatoire par domaine (annuaire, fournisseurs, clients, produits, taux), dérivé du
profil et de la graine : changer le nombre de fournisseurs ne change pas l'annuaire.
Complexité : O(salariés · UO) pour la vérité terrain des droits, O(n) pour le reste.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from decimal import Decimal

from morphic.demo.domain import vocabulary as vocab
from morphic.demo.domain.identifiers import (
    de_iban,
    de_vat_number,
    fr_iban,
    fr_vat_number,
    siren,
    user_name_part,
)
from morphic.demo.domain.model import (
    Account,
    DemoDataset,
    DemoGroup,
    DemoUser,
    ExchangeRate,
    Party,
    Product,
)
from morphic.demo.domain.profiles import ALL_STAFF, DOMAIN, EntitySpec, Profile, UnitSpec
from morphic.demo.domain.purchases import generate_purchases

_LANGUAGE = {"FR": "fr", "DE": "de"}


def generate(profile: Profile, seed: int) -> DemoDataset:
    def stream(name: str) -> random.Random:
        # Données de démonstration reproductibles, aucun usage de sécurité.
        return random.Random(f"{profile.name}:{seed}:{name}")  # noqa: S311

    users = _users(profile, stream("annuaire"))
    suppliers = _parties(profile.entities, stream("fournisseurs"), "F", lambda e: e.suppliers)
    products = _products(profile.products, stream("produits"))
    buyers = _buyers(profile.entities, stream("entites"))
    return DemoDataset(
        profile=profile.name,
        seed=seed,
        users=users,
        groups=_groups(profile, users),
        suppliers=suppliers,
        customers=_parties(profile.entities, stream("clients"), "C", lambda e: e.customers),
        products=products,
        accounts=_accounts(profile.entities),
        exchange_rates=_rates(stream("taux")),
        expected_rights=_expected_rights(profile, users),
        buyers=buyers,
        purchases=generate_purchases(profile, buyers, suppliers, products, stream("achats")),
    )


def _headcounts(profile: Profile, total: int) -> list[int]:
    """Répartition au plus fort reste : la somme vaut exactement `total`."""
    exact = [total * unit.share_permille for unit in profile.units]
    counts = [value // 1000 for value in exact]
    by_remainder = sorted(range(len(exact)), key=lambda i: (-(exact[i] % 1000), i))
    for index in by_remainder[: total - sum(counts)]:
        counts[index] += 1
    return counts


def _users(profile: Profile, rng: random.Random) -> tuple[DemoUser, ...]:
    taken: dict[str, int] = {}

    def user_name(given: str, family: str) -> str:
        base = f"{user_name_part(given)}.{user_name_part(family)}"
        taken[base] = taken.get(base, 0) + 1
        suffix = str(taken[base]) if taken[base] > 1 else ""
        return f"{base}{suffix}@{DOMAIN}"

    def employee(unit: UnitSpec, number: int) -> DemoUser:
        given = rng.choice(vocab.FIRST_NAMES[unit.language])
        family = rng.choice(vocab.LAST_NAMES[unit.language])
        return DemoUser(
            id=f"u-{1000 + number:05d}",
            user_name=user_name(given, family),
            given_name=given,
            family_name=family,
            language=unit.language,
            active=rng.randrange(1000) >= profile.inactive_permille,
            groups=(*unit.groups, ALL_STAFF),
        )

    users = [
        DemoUser(
            p.id,
            user_name(p.given_name, p.family_name),
            p.given_name,
            p.family_name,
            p.language,
            p.active,
            p.groups,
        )
        for p in profile.personas
    ]
    generated = profile.employees - len(users)
    for unit, count in zip(profile.units, _headcounts(profile, generated), strict=True):
        users.extend(employee(unit, len(users)) for _ in range(count))
    return tuple(users)


def _groups(profile: Profile, users: tuple[DemoUser, ...]) -> tuple[DemoGroup, ...]:
    return tuple(
        DemoGroup(f"g-{index:02d}", name, tuple(u.id for u in users if name in u.groups))
        for index, name in enumerate(profile.group_names, start=10)
    )


def _parties(
    entities: tuple[EntitySpec, ...],
    rng: random.Random,
    prefix: str,
    count: Callable[[EntitySpec], int],
) -> tuple[Party, ...]:
    names: set[str] = set()
    parties: list[Party] = []
    for entity in entities:
        language = _LANGUAGE[entity.country]
        for index in range(1, count(entity) + 1):
            name = _unique_company_name(language, rng, names)
            postal_code, city = rng.choice(vocab.CITIES[language])
            mailbox = "factures" if prefix == "F" else "achats"
            siren_number = siren(rng) if entity.country == "FR" else None
            parties.append(
                Party(
                    id=f"{prefix}-{entity.country}-{index:04d}",
                    name=name,
                    country=entity.country,
                    entity=entity.path,
                    street=f"{rng.randint(1, 180)} {rng.choice(vocab.STREETS[language])}",
                    postal_code=postal_code,
                    city=city,
                    email=f"{mailbox}@{user_name_part(name)}.test",
                    vat_number=fr_vat_number(siren_number) if siren_number else de_vat_number(rng),
                    siren=siren_number,
                    iban=fr_iban(rng) if entity.country == "FR" else de_iban(rng),
                )
            )
    return tuple(parties)


def _buyers(entities: tuple[EntitySpec, ...], rng: random.Random) -> tuple[Party, ...]:
    """Entités juridiques du groupe, avec leurs identifiants fictifs."""
    buyers = []
    for index, entity in enumerate(entities, start=1):
        language = _LANGUAGE[entity.country]
        postal_code, city = rng.choice(vocab.CITIES[language])
        siren_number = siren(rng) if entity.country == "FR" else None
        buyers.append(
            Party(
                id=f"E-{entity.country}-{index:02d}",
                name=entity.legal_name,
                country=entity.country,
                entity=entity.path,
                street=f"{rng.randint(1, 180)} {rng.choice(vocab.STREETS[language])}",
                postal_code=postal_code,
                city=city,
                email=f"factures@{entity.path}.{DOMAIN}",
                vat_number=fr_vat_number(siren_number) if siren_number else de_vat_number(rng),
                siren=siren_number,
                iban=fr_iban(rng) if entity.country == "FR" else de_iban(rng),
            )
        )
    return tuple(buyers)


def _unique_company_name(language: str, rng: random.Random, taken: set[str]) -> str:
    while True:
        family = rng.choice(vocab.LAST_NAMES[language])
        word = rng.choice(vocab.COMPANY_WORDS[language])
        form = rng.choice(vocab.LEGAL_FORMS[language])
        name = f"{word} {family} {form}" if language == "fr" else f"{family} {word} {form}"
        if name not in taken:
            taken.add(name)
            return name


def _products(count: int, rng: random.Random) -> tuple[Product, ...]:
    products = []
    for index in range(1, count + 1):
        family, label_fr, label_de, unit = rng.choice(vocab.PRODUCT_TYPES)
        variant_fr, variant_de = rng.choice(vocab.PRODUCT_VARIANTS)
        cents = rng.randint(150, 250_000)
        products.append(
            Product(
                sku=f"P-{index:04d}",
                label_fr=f"{label_fr} {variant_fr}",
                label_de=f"{label_de} {variant_de}",
                unit=unit,
                unit_price=f"{cents // 100}.{cents % 100:02d}",
                family=family,
            )
        )
    return tuple(products)


def _accounts(entities: tuple[EntitySpec, ...]) -> tuple[Account, ...]:
    group = [Account("groupe", number, label, None) for number, label in vocab.GROUP_ACCOUNTS]
    local = [
        Account(entity.path, number, label, group_number)
        for entity in entities
        for number, label, group_number in vocab.LOCAL_ACCOUNTS[entity.country]
    ]
    return (*group, *local)


def _rates(rng: random.Random) -> tuple[ExchangeRate, ...]:
    rates = []
    for currency, reference in vocab.EXCHANGE_RATES:
        factor = Decimal(10_000 + rng.randint(-200, 200)) / Decimal(10_000)
        value = (Decimal(reference) * factor).quantize(Decimal("0.0001"))
        rates.append(ExchangeRate(currency, str(value), vocab.RATES_DATE))
    return tuple(rates)


def _expected_rights(
    profile: Profile, users: tuple[DemoUser, ...]
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Vérité terrain : UO de rattachement et descendantes, rien pour un inactif."""
    mapping = dict(profile.group_units)
    units = sorted({ancestor for path in mapping.values() for ancestor in _with_ancestors(path)})
    rights = []
    for user in users:
        mine = [mapping[g] for g in user.groups if g in mapping] if user.active else []
        readable = tuple(u for u in units if any(u == m or u.startswith(f"{m}/") for m in mine))
        rights.append((user.user_name, readable))
    return tuple(rights)


def _with_ancestors(path: str) -> list[str]:
    parts = path.split("/")
    return ["/".join(parts[: i + 1]) for i in range(len(parts))]
