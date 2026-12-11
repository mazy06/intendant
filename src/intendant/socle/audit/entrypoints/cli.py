"""Commande `audit verify` : vérifie l'intégrité du journal d'audit d'un pack.

Codes de sortie : 0 journal intègre, 1 journal altéré.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer

from intendant.socle.audit.public import VerifyAuditLog

VerifierFactory = Callable[[Path], VerifyAuditLog]
EXIT_TAMPERED = 1


def build_audit_cli(verifier_for: VerifierFactory) -> typer.Typer:
    cli = typer.Typer(
        help="Journal d'audit chaîné : vérification d'intégrité.", no_args_is_help=True
    )

    @cli.command()
    def verify(
        pack: Annotated[Path, typer.Argument(help="Dossier du pack client")],
        ancre: Annotated[
            str | None,
            typer.Option(help="Hash d'une tête notée hors du journal (SIEM, ticket)"),
        ] = None,
    ) -> None:
        """Recalcule chaque hash et chaque lien ; signale modification, suppression, insertion."""
        report = verifier_for(pack).execute(ancre)
        if not report.intact:
            typer.echo(f"Journal altéré : {len(report.problems)} problème(s)")
            for problem in report.problems:
                typer.echo(f"- {problem}")
            raise typer.Exit(EXIT_TAMPERED)
        if report.head is None:
            typer.echo("Journal intègre : aucun événement")
            return
        typer.echo(f"Journal intègre : {report.count} événement(s)")
        typer.echo(f"Tête : n°{report.head.sequence} {report.head.hash}")
        typer.echo("Notez cette tête hors du journal, puis vérifiez avec --ancre.")

    return cli
