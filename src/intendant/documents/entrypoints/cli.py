"""Commandes `documents types` et `documents check` : catalogue des types de document d'une
UO et vérification d'un document (JSON) contre les champs de son type. `documents ingest` :
relève des sources d'une UO ; `documents worker` : traitement des documents admis.

Codes de sortie : 0 succès, 1 types invalides ou document non conforme, 2 entrée
inutilisable (pack illisible ou invalide, UO ou type inconnu, fichier illisible).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Annotated, Any, Protocol

import typer

from intendant.documents.public import (
    ApprovalTier,
    CatalogView,
    DocumentsError,
    DocumentType,
    DocumentTypeCatalog,
    IngestionReport,
    IngestSources,
    InvalidDocumentTypesError,
)

CatalogFactory = Callable[[Path], DocumentTypeCatalog]


class IngestionRuntime(Protocol):
    @property
    def ingest(self) -> IngestSources: ...

    @property
    def redis_url(self) -> str: ...

    def run_worker(self, *, burst: bool) -> int: ...

    def close(self) -> None: ...


IngestionFactory = Callable[[Path], IngestionRuntime]
EXIT_INVALID = 1
EXIT_UNUSABLE_INPUT = 2
OU_HELP = "Chemin de l'UO, par exemple exemple-france/bu-services ; vide pour le groupe"


def build_documents_cli(
    catalog_for: CatalogFactory, ingestion_for: IngestionFactory | None = None
) -> typer.Typer:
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

    if ingestion_for is not None:
        _ingestion_commands(cli, ingestion_for)
    return cli


def _ingestion_commands(cli: typer.Typer, ingestion_for: IngestionFactory) -> None:
    @cli.command()
    def ingest(
        pack: Annotated[Path, typer.Argument(help="Dossier du pack client")],
        ou: Annotated[str, typer.Option(help=OU_HELP)],
    ) -> None:
        """Relève une fois les sources de l'UO (dossiers, boîtes IMAP).

        Code 1 si une source est injoignable (les autres sont relevées quand même).
        """
        runtime = _run(lambda: ingestion_for(pack))
        try:
            report = _run(lambda: runtime.ingest.execute(ou))
        finally:
            runtime.close()
        _show_report(report)
        if report.errors:
            raise typer.Exit(EXIT_INVALID)

    @cli.command()
    def worker(
        pack: Annotated[Path, typer.Argument(help="Dossier du pack client")],
        burst: Annotated[  # noqa: FBT002 (option booléenne --burst, imposée par Typer)
            bool, typer.Option(help="S'arrête quand la file est vide")
        ] = False,
    ) -> None:
        """Démarre le traitement `document_recu` de chaque document admis (file Redis)."""
        runtime = _run(lambda: ingestion_for(pack))
        try:
            if not runtime.redis_url:
                typer.echo(
                    "Erreur : INTENDANT_REDIS_URL absent ; sans file, `ingest` traite aussitôt",
                    err=True,
                )
                raise typer.Exit(EXIT_UNUSABLE_INPUT)
            done = _run(lambda: runtime.run_worker(burst=burst))
        finally:
            runtime.close()
        typer.echo(f"{done} document(s) traité(s)")


def _show_report(report: IngestionReport) -> None:
    for source in sorted(set(report.by_source) | set(report.errors)):
        if source in report.errors:
            typer.echo(f"{source} : injoignable ({report.errors[source]})", err=True)
            continue
        counts = report.counts(source)
        typer.echo(f"{source} : " + ", ".join(f"{n} {o}" for o, n in sorted(counts.items())))
    if not report.by_source and not report.errors:
        typer.echo("Aucune source déclarée pour cette UO")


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
