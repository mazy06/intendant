"""Commandes `pack validate` et `pack resolve`.

Les adaptateurs arrivent par la fabrique `services_for`, fournie par `bootstrap`.
Codes de sortie : 0 succès, 1 pack invalide, 2 entrée inutilisable (pack illisible, UO inconnue,
secret introuvable). Aucune valeur de secret n'est jamais affichée.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer

from morphic.organisation.public import (
    InvalidOrgUnitPathError,
    InvalidPackError,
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
        """Vérifie le schéma, les références de secrets et les surcharges interdites."""
        violations = _run(services_for(pack).validate.execute)
        if not violations:
            typer.echo(f"Pack valide : {pack}")
            return
        typer.echo(f"Pack invalide : {len(violations)} erreur(s)")
        for violation in violations:
            typer.echo(f"- {violation.source} : {violation.path} {violation.reason}")
        raise typer.Exit(EXIT_INVALID_PACK)

    @cli.command()
    def resolve(
        pack: Annotated[Path, typer.Argument(help="Dossier du pack client")],
        ou: Annotated[
            str, typer.Option(help="Chemin de l'UO, par exemple exemple-france/bu-services")
        ] = "",
        secrets: Annotated[  # noqa: FBT002 (option booléenne --secrets, imposée par Typer)
            bool, typer.Option("--secrets", help="Résoudre les secrets (affichés masqués)")
        ] = False,
    ) -> None:
        """Affiche la configuration effective d'une UO et l'origine de chaque valeur."""
        if secrets:
            runtime = _run(lambda: services_for(pack).runtime.execute(OrgUnitPath(ou)))
            for path in sorted(runtime.configuration.values):
                # Un secret résolu est un `SecretValue`, dont la représentation est `***`.
                typer.echo(f"{path} = {runtime.value(path)!r}    ← {runtime.origin(path)}")
            typer.echo(f"{len(runtime.secret_paths())} secret(s) résolu(s), valeurs masquées")
            return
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
    except InvalidPackError as error:
        typer.echo(f"Erreur : pack invalide, {error}", err=True)
        raise typer.Exit(EXIT_INVALID_PACK) from error
    except (OrganisationError, InvalidOrgUnitPathError) as error:
        typer.echo(f"Erreur : {error}", err=True)
        raise typer.Exit(EXIT_UNUSABLE_INPUT) from error
