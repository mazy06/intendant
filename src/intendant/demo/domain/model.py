"""Données du groupe fictif : annuaire, référentiels et vérité terrain."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from intendant.demo.domain.defect_rates import DefectRates
    from intendant.demo.domain.documents import BusinessDocument, Purchase
    from intendant.demo.domain.knowledge import KnowledgeCorpus


@dataclass(frozen=True)
class DemoUser:
    id: str
    user_name: str
    given_name: str
    family_name: str
    language: str
    active: bool
    groups: tuple[str, ...]


@dataclass(frozen=True)
class DemoGroup:
    id: str
    display_name: str
    members: tuple[str, ...]


@dataclass(frozen=True)
class Party:
    """Fournisseur ou client fictif."""

    id: str
    name: str
    country: str
    entity: str
    street: str
    postal_code: str
    city: str
    email: str
    vat_number: str
    siren: str | None
    iban: str
    fictitious: bool = True


@dataclass(frozen=True)
class Product:
    sku: str
    label_fr: str
    label_de: str
    unit: str
    unit_price: str
    family: str


@dataclass(frozen=True)
class Account:
    scope: str
    number: str
    label: str
    group_account: str | None


@dataclass(frozen=True)
class ExchangeRate:
    currency: str
    per_eur: str
    date: str


@dataclass(frozen=True)
class DemoDataset:
    profile: str
    seed: int
    users: tuple[DemoUser, ...]
    groups: tuple[DemoGroup, ...]
    suppliers: tuple[Party, ...]
    customers: tuple[Party, ...]
    products: tuple[Product, ...]
    accounts: tuple[Account, ...]
    exchange_rates: tuple[ExchangeRate, ...]
    expected_rights: tuple[tuple[str, tuple[str, ...]], ...]
    buyers: tuple[Party, ...] = ()
    """Entités du groupe, acheteuses dans les documents."""
    purchases: tuple[Purchase, ...] = ()
    """Transactions telles qu'elles se sont passées : la vérité du rapprochement."""
    documents: tuple[BusinessDocument, ...] = ()
    """Documents tels que reçus, défauts compris, puis documents ajoutés."""
    defect_rates: DefectRates | None = None
    knowledge: KnowledgeCorpus | None = None
