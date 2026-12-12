import json
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Annotated

import typer

from intendant.connaissances.application.answer import KnowledgeAssistant
from intendant.connaissances.application.results import CatalogError, InputError, Inspection
from intendant.connaissances.application.search import KnowledgeSearch
from intendant.connaissances.application.sync import SynchronizeFolder
from intendant.connaissances.domain.catalog import Mode
from intendant.connaissances.domain.search import MAX_RESULTS
from intendant.organisation.public import AuditUnavailableError

ServiceFactory = Callable[[Path, Path, Path], SynchronizeFolder]
SearchFactory = Callable[[Path, Path, Path, Path], KnowledgeSearch]
AssistantFactory = Callable[[Path, Path, Path, Path], KnowledgeAssistant]
Model = Annotated[Path, typer.Option("--modele", help="Dossier du modèle ONNX local")]
Folder = Annotated[Path, typer.Option("--dossier", help="Dossier contenant index.jsonl")]
Scim = Annotated[Path, typer.Option("--scim", help="Dossier de l'export SCIM complet")]


def _report(inspection: Inspection) -> dict[str, object]:
    return {
        "statut": inspection.status,
        "documents": inspection.documents,
        "anomalies": [
            {"document": finding.document, "motif": finding.reason, "groupe": finding.group}
            for finding in inspection.findings
        ],
        "erreur": inspection.error,
    }


def _emit(report: dict[str, object], exit_code: int) -> None:
    typer.echo(json.dumps(report, ensure_ascii=False))
    if exit_code:
        raise typer.Exit(exit_code)


def build_knowledge_cli(
    factory: ServiceFactory, search_factory: SearchFactory, assistant_factory: AssistantFactory
) -> typer.Typer:
    cli = typer.Typer(help="Dossiers de connaissances et contrôle des accès.")

    @cli.command("auditer")
    def audit(pack: Path, dossier: Folder, scim: Scim) -> None:
        """Contrôle les ACL du dossier. Produit un rapport JSON."""
        try:
            inspection = factory(pack, dossier, scim).audit()
        except AuditUnavailableError:
            _emit({"statut": "erreur", "erreur": "journal d'audit indisponible"}, 2)
            return
        exit_code = 2 if inspection.error else int(bool(inspection.findings))
        _emit(_report(inspection), exit_code)

    @cli.command("synchroniser")
    def sync(
        pack: Path,
        dossier: Folder,
        scim: Scim,
        mode: Annotated[Mode, typer.Option(help="Politique d'admission")] = Mode.STRICT,
    ) -> None:
        """Actualise le catalogue local après contrôle des ACL."""
        try:
            result = factory(pack, dossier, scim).execute(mode)
        except (AuditUnavailableError, CatalogError) as error:
            _emit({"statut": "erreur", "erreur": str(error)}, 2)
            return
        changes = result.changes
        exit_code = 2 if result.inspection.error else int(result.status == "bloque")
        _emit(
            _report(result.inspection)
            | {
                "statut": result.status,
                "ajouts": changes.added,
                "modifications": changes.edited,
                "suppressions": changes.deleted,
                "droits_modifies": changes.access_changed,
            },
            exit_code,
        )

    _register_search(cli, search_factory)
    _register_answer(cli, assistant_factory)
    return cli


def _register_search(cli: typer.Typer, search_factory: SearchFactory) -> None:
    @cli.command("indexer")
    def index(pack: Path, dossier: Folder, scim: Scim, modele: Model) -> None:
        """Encode les passages admis et publie leur index vectoriel."""
        try:
            result = search_factory(pack, dossier, scim, modele).index()
        except (AuditUnavailableError, CatalogError, InputError) as error:
            _emit({"statut": "erreur", "erreur": str(error)}, 2)
            return
        _emit({"statut": "indexe", "documents": result.documents, "passages": result.passages}, 0)

    @cli.command("rechercher")
    def search(
        pack: Path,
        question: str,
        dossier: Folder,
        scim: Scim,
        modele: Model,
        lecteur: Annotated[str, typer.Option(help="Identifiant SCIM simulé par l'opérateur local")],
        limite: Annotated[int, typer.Option(min=1, max=MAX_RESULTS)] = 5,
    ) -> None:
        """Recherche des passages en appliquant les droits du lecteur simulé."""
        try:
            hits = search_factory(pack, dossier, scim, modele).search(lecteur, question, limite)
        except (AuditUnavailableError, CatalogError, InputError) as error:
            _emit({"statut": "erreur", "erreur": str(error)}, 2)
            return
        _emit({"statut": "ok", "passages": [asdict(hit) for hit in hits]}, 0)


def _register_answer(cli: typer.Typer, factory: AssistantFactory) -> None:
    @cli.command("repondre")
    def answer(
        pack: Path,
        question: str,
        dossier: Folder,
        scim: Scim,
        modele: Model,
        lecteur: Annotated[str, typer.Option(help="Identifiant SCIM simulé")],
        langue: Annotated[str, typer.Option(help="Langue de réponse (fr/de)")] = "fr",
    ) -> None:
        """Répond à une question avec un passage autorisé."""
        try:
            assistant = factory(pack, dossier, scim, modele)
            result = assistant.ask(lecteur, question, langue, login=False)
        except (AuditUnavailableError, CatalogError, InputError) as error:
            _emit({"statut": "erreur", "erreur": str(error)}, 2)
            return
        _emit(asdict(result), 0)
