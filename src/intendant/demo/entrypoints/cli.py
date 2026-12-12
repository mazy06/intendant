"""Commandes `intendant demo` : génération du groupe fictif et injection dans les ERP."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer

from intendant.demo.public import (
    PROFILES,
    DatasetNotFoundError,
    DefectKind,
    ErpInjectionError,
    GenerateDemoGroup,
    InjectDemoGroup,
    InjectionResult,
    InvalidDefectRatesError,
    OutputNotOwnedError,
    UnknownProfileError,
)

EXIT_REFUSED = 2
EXIT_ERP_FAILED = 1


def build_demo_cli(
    generator_factory: Callable[[], GenerateDemoGroup],
    injector_factory: Callable[[], InjectDemoGroup],
) -> typer.Typer:
    cli = typer.Typer(
        help="Groupe fictif de démonstration (données et vérité terrain).", no_args_is_help=True
    )

    @cli.command()
    def generate(
        out: Annotated[Path, typer.Option(help="Dossier de sortie (vide ou issu du générateur)")],
        seed: Annotated[
            int, typer.Option(min=0, max=2**63 - 1, help="Graine : même graine, mêmes fichiers")
        ] = 42,
        profile: Annotated[
            str, typer.Option(help=f"Profil : {', '.join(sorted(PROFILES))}")
        ] = "eti-standard",
        defauts: Annotated[
            Path | None,
            typer.Option(
                "--defauts",
                help='Proportions de défauts en %, fichier JSON (ex. {"scan": 20, "doublon": 5}) ; '
                "les défauts absents gardent la valeur du profil",
            ),
        ] = None,
        sans_defauts: Annotated[  # noqa: FBT002 (option booléenne --sans-defauts, imposée par Typer)
            bool,
            typer.Option("--sans-defauts", help="Aucun défaut volontaire dans les pièces d'achat"),
        ] = False,
    ) -> None:
        """Génère annuaire SCIM, référentiels, documents d'achat avec leurs défauts
        volontaires, corpus de connaissances du profil ETI et vérité terrain reproductible."""
        try:
            overrides = _defect_overrides(defauts, without=sans_defauts)
            report = generator_factory().execute(profile, seed, out, overrides)
        except (UnknownProfileError, OutputNotOwnedError, InvalidDefectRatesError) as error:
            typer.echo(f"Génération refusée : {error}", err=True)
            raise typer.Exit(EXIT_REFUSED) from error
        typer.echo(
            f"Groupe fictif « {report.profile} » (graine {report.seed}) écrit dans {out} : "
            f"{report.users} salariés, {report.suppliers} fournisseurs, "
            f"{report.customers} clients, {report.products} produits, "
            f"{report.documents} documents d'achat, dont {report.defects} avec un défaut volontaire"
        )

    @cli.command()
    def inject(
        source: Annotated[
            Path, typer.Option("--from", help="Dossier écrit par `intendant demo generate`")
        ],
    ) -> None:
        """Injecte fournisseurs, produits, UO, commandes et réceptions du jeu dans l'ERP de
        chaque entité (Odoo pour la France, ERPNext pour l'Allemagne). Rejouable : ce qui est
        déjà dans l'ERP n'est pas recréé."""
        try:
            result = injector_factory().execute(source)
        except DatasetNotFoundError as error:
            typer.echo(f"Injection refusée : {error}", err=True)
            raise typer.Exit(EXIT_REFUSED) from error
        except ErpInjectionError as error:
            typer.echo(f"Injection interrompue : {error}. Relancez-la pour la reprendre.", err=True)
            raise typer.Exit(EXIT_ERP_FAILED) from error
        _print_injection(result)

    return cli


def _print_injection(result: InjectionResult) -> None:
    for report in result.reports:
        created = ", ".join(f"{n} {kind}" for kind, n in report.created.items()) or "rien"
        existing = sum(report.existing.values())
        typer.echo(f"{report.entity} → {report.erp} : créés {created} ; déjà présents {existing}")
    for entity in result.skipped:
        typer.echo(f"{entity} : aucun ERP configuré, rien d'injecté", err=True)


def _defect_overrides(path: Path | None, *, without: bool) -> dict[str, object]:
    """Proportions lues dans `path`, toutes à zéro avec `--sans-defauts`."""
    if without and path is not None:
        raise InvalidDefectRatesError("--defauts et --sans-defauts s'excluent")
    if without:
        return {kind.value: 0 for kind in DefectKind}
    if path is None:
        return {}
    try:
        overrides = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise InvalidDefectRatesError(f"fichier de défauts illisible ({path}) : {error}") from error
    if not isinstance(overrides, dict):
        raise InvalidDefectRatesError(f"{path} : objet JSON attendu, défaut → pourcentage")
    return overrides
