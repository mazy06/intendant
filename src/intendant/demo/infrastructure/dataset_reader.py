"""Relit un jeu écrit par `JsonFilesDatasetWriter` (référentiels et `transactions/achats.jsonl`)
et en tire les chargements des ERP. Ne relit ni les PDF ni la vérité terrain : l'injection
ne porte que sur les référentiels, les commandes et les réceptions."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from intendant.demo.application.inject import DatasetNotFoundError
from intendant.demo.domain.injection import (
    EntityLoad,
    OrderLine,
    PurchaseToInject,
    ReceivedLine,
)
from intendant.demo.domain.model import Party, Product
from intendant.demo.infrastructure.files import MANIFEST


class JsonFilesDatasetReader:
    def read(self, folder: Path) -> tuple[EntityLoad, ...]:
        if not (folder / MANIFEST).is_file():
            raise DatasetNotFoundError(
                f"{folder} ne contient pas de jeu généré : lancez d'abord `intendant demo generate`"
            )
        try:
            return _loads(folder)
        except (OSError, ValueError, KeyError) as error:
            raise DatasetNotFoundError(f"{folder} : jeu généré illisible ({error})") from error


def _loads(folder: Path) -> tuple[EntityLoad, ...]:
    buyers = [_party(p) for p in _json(folder / "referentiels/entites.json")["entites"]]
    suppliers = [
        _party(p) for p in _json(folder / "referentiels/fournisseurs.json")["fournisseurs"]
    ]
    products = tuple(_product(p) for p in _json(folder / "referentiels/produits.json")["produits"])
    purchases = [
        (row["entite"], _purchase(row)) for row in _jsonl(folder / "transactions/achats.jsonl")
    ]
    return tuple(EntityLoad.of(buyer, suppliers, products, purchases) for buyer in buyers)


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _jsonl(path: Path) -> list[Any]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _party(row: dict[str, Any]) -> Party:
    address = row["adresse"]
    return Party(
        id=row["id"],
        name=row["nom"],
        country=row["pays"],
        entity=row["entite"],
        street=address["rue"],
        postal_code=address["code_postal"],
        city=address["ville"],
        email=row["email"],
        vat_number=row["tva"],
        siren=row["siren"],
        iban=row["iban"],
        fictitious=row["fictif"],
    )


def _product(row: dict[str, Any]) -> Product:
    return Product(
        sku=row["sku"],
        label_fr=row["libelle"]["fr"],
        label_de=row["libelle"]["de"],
        unit=row["unite"],
        unit_price=row["prix_unitaire_eur"],
        family=row["famille"],
    )


def _purchase(row: dict[str, Any]) -> PurchaseToInject:
    order, receipt = row["commande"], row["reception"]
    return PurchaseToInject(
        order_number=order["numero"],
        order_date=date.fromisoformat(order["date"]),
        supplier=row["fournisseur"],
        org_unit=row["uo"],
        lines=tuple(
            OrderLine(line["reference"], line["quantite"], Decimal(line["prix_unitaire"]))
            for line in order["lignes"]
        ),
        receipt_number=receipt["numero"],
        receipt_date=date.fromisoformat(receipt["date"]),
        received=tuple(
            ReceivedLine(line["reference"], line["recue"]) for line in receipt["lignes"]
        ),
    )
