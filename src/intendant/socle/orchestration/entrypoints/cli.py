"""Commandes `workflow start`, `workflow decide` et `workflow status`.

Codes de sortie : 0 succès, 1 décision refusée ou traitement en échec, 2 demande invalide,
traitement inconnu ou base des traitements indisponible.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer

from intendant.socle.audit.public import AuditLogError, InvalidAuditEntryError
from intendant.socle.orchestration.public import (
    Decision,
    DecisionRefusedError,
    OrchestrationError,
    RunRequest,
    RunState,
    RunStatus,
    WorkflowServices,
)

ServicesFactory = Callable[[Path], WorkflowServices]
EXIT_REFUSED = 1
EXIT_FAILED = 2
_FAILURES = (OrchestrationError, AuditLogError, InvalidAuditEntryError)


def build_workflow_cli(services_for: ServicesFactory) -> typer.Typer:
    cli = typer.Typer(
        help="Traitements en étapes : pause pour validation humaine et reprise.",
        no_args_is_help=True,
    )

    @cli.command()
    def start(
        pack: Annotated[Path, typer.Argument(help="Dossier du pack client")],
        workflow: Annotated[
            str, typer.Argument(help="Traitement, par exemple approbation_depense")
        ],
        uo: Annotated[str, typer.Option(help="UO du traitement")],
        entree: Annotated[
            list[str] | None, typer.Option(help="Entrée nom=valeur, répétable")
        ] = None,
    ) -> None:
        """Lance un traitement jusqu'à sa fin ou sa première pause."""
        inputs = dict(item.split("=", 1) for item in entree or [] if "=" in item)
        _run(services_for, pack, lambda s: s.start.execute(RunRequest(workflow, uo, inputs)))

    @cli.command()
    def decide(
        pack: Annotated[Path, typer.Argument(help="Dossier du pack client")],
        run_id: Annotated[str, typer.Argument(help="Identifiant du traitement")],
        uo: Annotated[str, typer.Option(help="UO de la personne qui décide")],
        decision: Annotated[Decision, typer.Option(help="Décision humaine")],
    ) -> None:
        """Reprend un traitement en attente avec la décision humaine."""
        _run(services_for, pack, lambda s: s.resume.execute(run_id, uo, decision))

    @cli.command()
    def retry(
        pack: Annotated[Path, typer.Argument(help="Dossier du pack client")],
        run_id: Annotated[str, typer.Argument(help="Identifiant du traitement")],
    ) -> None:
        """Relance l'envoi ERP d'un traitement en attente de reprise technique."""
        _run(services_for, pack, lambda s: s.retry(run_id))

    @cli.command()
    def status(
        pack: Annotated[Path, typer.Argument(help="Dossier du pack client")],
        run_id: Annotated[str, typer.Argument(help="Identifiant du traitement")],
    ) -> None:
        """Affiche l'état d'un traitement."""
        _run(services_for, pack, lambda s: s.runs.execute(run_id))

    return cli


def _run(
    services_for: ServicesFactory, pack: Path, action: Callable[[WorkflowServices], RunState]
) -> None:
    try:
        services = services_for(pack)
    except _FAILURES as error:
        typer.echo(f"Traitement impossible : {error}", err=True)
        raise typer.Exit(EXIT_FAILED) from None
    try:
        state = action(services)
    except DecisionRefusedError as error:
        typer.echo(f"Décision refusée : {error}", err=True)
        raise typer.Exit(EXIT_REFUSED) from None
    except (*_FAILURES, ValueError) as error:
        typer.echo(f"Traitement impossible : {error}", err=True)
        raise typer.Exit(EXIT_FAILED) from None
    finally:
        services.close()
    typer.echo(_describe(state))
    if state.status is RunStatus.ECHEC:
        raise typer.Exit(EXIT_REFUSED)


def _describe(state: RunState) -> str:
    head = f"Traitement {state.run_id} ({state.workflow}, UO {state.org_unit or 'groupe'}) : "
    if state.status is RunStatus.EN_ATTENTE:
        return head + f"en attente à l'étape {state.step}"
    if state.status is RunStatus.ECHEC:
        return head + f"en échec à l'étape {state.step}"
    return head + f"terminé, décision {state.outcome}"
