"""Périmètre et outils que la console peut suspendre."""

from typing import Final, Literal, get_args

Tool = Literal[
    "produit",
    "releve",
    "classification_llm",
    "extraction_llm",
    "validation",
    "brouillon_erp",
    "rechercher_factures",
    "lire_facture",
    "demander_brouillon",
]
TOOLS: Final[tuple[Tool, ...]] = get_args(Tool)


def ancestors(unit: str) -> tuple[str, ...]:
    parts = unit.split("/") if unit else []
    return ("", *("/".join(parts[:end]) for end in range(1, len(parts) + 1)))
