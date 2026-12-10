"""Commandes `morphic demo` : génération du groupe fictif."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer

from morphic.demo.public import (
    PROFILES,
    GenerateDemoGroup,
    OutputNotOwnedError,
    UnknownProfileError,
)

EXIT_REFUSED = 2


def build_demo_cli(generator_factory: Callable[[], GenerateDemoGroup]) -> typer.Typer:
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
    ) -> None:
        """Génère annuaire SCIM, référentiels, documents d'achat et vérité terrain,
        de façon reproductible."""
        try:
            report = generator_factory().execute(profile, seed, out)
        except (UnknownProfileError, OutputNotOwnedError) as error:
            typer.echo(f"Génération refusée : {error}", err=True)
            raise typer.Exit(EXIT_REFUSED) from error
        typer.echo(
            f"Groupe fictif « {report.profile} » (graine {report.seed}) écrit dans {out} : "
            f"{report.users} salariés, {report.suppliers} fournisseurs, "
            f"{report.customers} clients, {report.products} produits, "
            f"{report.documents} documents d'achat"
        )

    return cli
