"""Commandes `documents types` et `documents check` : catalogue des types de document d'une
UO et vérification d'un document (JSON) contre les champs de son type.

Codes de sortie : 0 succès, 1 types invalides ou document non conforme, 2 entrée
inutilisable (pack illisible ou invalide, UO ou type inconnu, fichier illisible).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Annotated, Any

import typer

from morphic.documents.public import (
    ApprovalTier,
    CatalogView,
    DocumentsError,
    DocumentType,
    DocumentTypeCatalog,
    InvalidDocumentTypesError,
)

CatalogFactory = Callable[[Path], DocumentTypeCatalog]
EXIT_INVALID = 1
EXIT_UNUSABLE_INPUT = 2
OU_HELP = "Chemin de l'UO, par exemple exemple-france/bu-services ; vide pour le groupe"


def build_documents_cli(catalog_for: CatalogFactory) -> typer.Typer:
    cli = typer.Typer(
        help="Produit A : types de document déclarés dans le pack.", no_args_is_help=True
    )

    @cli.command()
    def types(
        pack: Annotated[Path, typer.Argument(help="Dossier du pack client")],
        ou: Annotated[str, typer.Option(help=OU_HELP)] = "",
    ) -> None:
        """Affiche les types de document effectifs d'une UO et l'origine de chaque valeur."""
        view = _run(lambda: catalog_for(pack).types_for(ou))
        for doc_type in view.types:
            _show(doc_type, view)
        typer.echo(f"{len(view.types)} type(s) de document pour {ou or 'le groupe'}")

    @cli.command()
    def check(
        pack: Annotated[Path, typer.Argument(help="Dossier du pack client")],
        document: Annotated[Path, typer.Argument(help="Document extrait, au format JSON")],
        type_: Annotated[str, typer.Option("--type", help="Type de document")],
        ou: Annotated[str, typer.Option(help=OU_HELP)] = "",
    ) -> None:
        """Vérifie qu'un document respecte les champs de son type."""
        content = _read_json(document)
        problems = _run(lambda: catalog_for(pack).check_document(ou, type_, content))
        for problem in problems:
            typer.echo(f"- {problem}", err=True)
        if problems:
            typer.echo(
                f"Document non conforme au type {type_} ({len(problems)} problème(s))", err=True
            )
            raise typer.Exit(EXIT_INVALID)
        typer.echo(f"Document conforme au type {type_}")

    return cli


def _run[T](action: Callable[[], T]) -> T:
    try:
        return action()
    except InvalidDocumentTypesError as error:
        typer.echo(str(error), err=True)
        for problem in error.problems:
            typer.echo(f"- {problem}", err=True)
        raise typer.Exit(EXIT_INVALID) from None
    except DocumentsError as error:
        typer.echo(f"Erreur : {error}", err=True)
        raise typer.Exit(EXIT_UNUSABLE_INPUT) from None


def _read_json(path: Path) -> Mapping[str, Any]:
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        typer.echo(f"Erreur : {path} illisible ({error.__class__.__name__})", err=True)
        raise typer.Exit(EXIT_UNUSABLE_INPUT) from None
    if not isinstance(content, Mapping):
        typer.echo(f"Erreur : {path} doit contenir un objet JSON", err=True)
        raise typer.Exit(EXIT_UNUSABLE_INPUT)
    return content


def _show(doc_type: DocumentType, view: CatalogView) -> None:
    lines = [
        ("modèle canonique", doc_type.canonical or "aucun", "canonical"),
        ("champs", ", ".join(sorted(doc_type.fields.get("properties", {}))), "fields"),
        ("contrôles", ", ".join(doc_type.controls), "controls"),
        (
            "revue humaine obligatoire",
            ", ".join(doc_type.human_review_always),
            "human_review_always",
        ),
        ("confiance minimale", str(doc_type.auto_validate_threshold), "auto_validate_threshold"),
        ("montant maximal sans humain", _amount(doc_type.max_auto_amount), "max_auto_amount"),
        ("action", doc_type.action.value, "action"),
        ("circuit", _tiers(doc_type.approval), "approval"),
    ]
    typer.echo(f"{doc_type.name} : {doc_type.label}{_origin(view, doc_type, 'label')}")
    for label, value, parameter in lines:
        typer.echo(f"  {label} : {value}{_origin(view, doc_type, parameter)}")


def _origin(view: CatalogView, doc_type: DocumentType, parameter: str) -> str:
    source = view.origin(doc_type.name, parameter)
    return f"    ← {source}" if source else ""


def _tiers(tiers: Sequence[ApprovalTier]) -> str:
    if len(tiers) == 1:
        return f"tous montants : {', '.join(tiers[0].roles)}"
    return " ; ".join(
        f"{'au-delà' if t.up_to is None else "jusqu'à " + _amount(t.up_to)} : {', '.join(t.roles)}"
        for t in tiers
    )


def _amount(value: float) -> str:
    return f"{value:g}"
