"""Commandes `pack validate` et `pack resolve`.

Les adaptateurs arrivent par la fabrique `services_for`, fournie par `bootstrap`.
Codes de sortie : 0 succès, 1 pack invalide, 2 entrée inutilisable (pack illisible, UO inconnue).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer

from plateforme.organisation.public import (
    InvalidOrgUnitPathError,
    OrganisationError,
    OrgUnitPath,
    PackServices,
)

ServicesFactory = Callable[[Path], PackServices]
EXIT_INVALID_PACK = 1
EXIT_UNUSABLE_INPUT = 2


def build_pack_cli(services_for: ServicesFactory) -> typer.Typer:
    cli = typer.Typer(
        help="Packs client : validation et configuration effective par UO.", no_args_is_help=True
    )

    @cli.command()
    def validate(pack: Annotated[Path, typer.Argument(help="Dossier du pack client")]) -> None:
        """Vérifie qu'aucune surcharge n'assouplit une règle du groupe ni ne modifie un verrou."""
        violations = _run(services_for(pack).validate.execute)
        if not violations:
            typer.echo(f"Pack valide : {pack}")
            return
        typer.echo(f"Pack invalide : {len(violations)} surcharge(s) interdite(s)")
        for violation in violations:
            typer.echo(f"- {violation.source} : {violation.path} {violation.reason}")
        raise typer.Exit(EXIT_INVALID_PACK)

    @cli.command()
    def resolve(
        pack: Annotated[Path, typer.Argument(help="Dossier du pack client")],
        ou: Annotated[
            str, typer.Option(help="Chemin de l'UO, par exemple exemple-france/bu-services")
        ] = "",
    ) -> None:
        """Affiche la configuration effective d'une UO et l'origine de chaque valeur."""
        resolution = _run(lambda: services_for(pack).resolve.execute(OrgUnitPath(ou)))
        configuration = resolution.configuration
        for path in sorted(configuration.values):
            typer.echo(f"{path} = {configuration.values[path]!r}    ← {configuration.origin(path)}")
        if resolution.violations:
            count = len(resolution.violations)
            typer.echo(f"Attention : {count} surcharge(s) interdite(s), voir `pack validate`")

    return cli


def _run[T](action: Callable[[], T]) -> T:
    """Exécute un cas d'usage et traduit les erreurs métier en message et code de sortie."""
    try:
        return action()
    except (OrganisationError, InvalidOrgUnitPathError) as error:
        typer.echo(f"Erreur : {error}", err=True)
        raise typer.Exit(EXIT_UNUSABLE_INPUT) from error
