"""Adaptateur `IngestionConfigSource` : bornes et sources d'une UO, lues dans sa
configuration d'exécution (pack valide, secrets résolus, résolution auditée)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from intendant.documents.application.errors import DocumentsError
from intendant.documents.domain.ingestion import (
    IngestionConfig,
    IngestionLimits,
    InvalidSourceError,
    SourceKind,
    read_sources,
    source_problems,
)
from intendant.documents.infrastructure.intake_selection import IntakeSelection
from intendant.documents.infrastructure.pack import sources_of
from intendant.organisation.public import (
    InvalidOrgUnitPathError,
    OrganisationError,
    OrgUnitPath,
    ResolveRuntimeConfiguration,
    RuntimeConfiguration,
)

INGESTION = "products.documents.ingestion"
SOURCES = "products.documents.sources"


class PackIngestionConfig:
    def __init__(
        self, runtime: ResolveRuntimeConfiguration, selection: IntakeSelection | None = None
    ) -> None:
        self._runtime = runtime
        self._selection = selection

    def for_unit(self, org_unit: str) -> IngestionConfig:
        try:
            runtime = self._runtime.execute(OrgUnitPath(org_unit), SOURCES)
        except (OrganisationError, InvalidOrgUnitPathError) as error:
            raise DocumentsError(str(error)) from error
        # Revérifié à chaque relève : un pack non validé n'ouvre pas de boîte non autorisée.
        problems = source_problems(*sources_of(runtime.configuration))
        if problems:
            first = problems[0]
            raise DocumentsError(
                f"source interdite, {first.parameter} ({first.file}) : {first.reason}"
            )
        try:
            sources = read_sources(_tree(_section(runtime, SOURCES)))
            if self._selection and (selected := self._selection.selected_source(org_unit)):
                sources = (
                    *[source for source in sources if source.kind is not SourceKind.FOLDER],
                    selected,
                )
            return IngestionConfig(
                IngestionLimits.from_config(_section(runtime, INGESTION)),
                sources,
            )
        except InvalidSourceError as error:
            raise DocumentsError(f"source mal déclarée, {error}") from error
        except (ValueError, OSError):
            raise DocumentsError("source de synchronisation indisponible") from None


def _section(runtime: RuntimeConfiguration, prefix: str) -> dict[str, Any]:
    """Valeurs sous `prefix`, secrets résolus (`SecretValue`), chemin relatif à `prefix`."""
    start = f"{prefix}."
    return {
        path[len(start) :]: runtime.value(path)
        for path in runtime.configuration.values
        if path.startswith(start)
    }


def _tree(flat: Mapping[str, Any]) -> dict[str, Any]:
    tree: dict[str, Any] = {}
    for path, value in flat.items():
        name, _, key = path.partition(".")
        tree.setdefault(name, {})[key] = value
    return tree
