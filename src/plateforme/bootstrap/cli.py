"""Point d'entrée `plateforme` : CLI câblée avec les adaptateurs réels."""

from __future__ import annotations

import typer

from plateforme.bootstrap.services import build_pack_services
from plateforme.organisation.entrypoints.cli import build_pack_cli

app = typer.Typer(help="Plateforme d'agents IA déclinable en entreprise.", no_args_is_help=True)
app.add_typer(build_pack_cli(build_pack_services), name="pack")
