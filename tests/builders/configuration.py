"""Constructeurs lisibles de couches et de politiques de fusion."""

from __future__ import annotations

from plateforme.organisation.domain.configuration import Layer, MergePolicy, MergeStrategy

BASE = "produit/defaults.yaml"
GROUPE = "pack.yaml"
ENTITE = "overlays/exemple-deutschland/_entite.yaml"
BU = "overlays/exemple-deutschland/bu-equipements.yaml"


def layer(source: str, **values: object) -> Layer:
    return Layer(source=source, values=values)


def policy(**strategies: str) -> MergePolicy:
    """`policy(**{"products.documents.max_auto_amount": "plafond"})`."""
    return MergePolicy({path: MergeStrategy(name) for path, name in strategies.items()})
