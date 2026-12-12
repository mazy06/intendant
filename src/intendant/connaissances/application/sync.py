"""Préparer les seules pièces autorisées avant de les admettre au catalogue."""

from collections.abc import Mapping
from dataclasses import dataclass

from intendant.connaissances.application.ports import Catalog, DirectorySource, DocumentSource
from intendant.connaissances.application.results import InputError, Inspection, Plan, SyncResult
from intendant.connaissances.domain.catalog import Entry, Finding, Mode, review
from intendant.organisation.public import AuditTrail, Tracer


@dataclass(frozen=True)
class SynchronizeFolder:
    source: DocumentSource
    directory: DirectorySource
    catalog: Catalog
    journal: AuditTrail
    tracer: Tracer

    def audit(self) -> Inspection:
        with self.tracer.span("connaissances.audit_permissions", ""):
            plan = self._inspect()
            self._record("connaissances.audit_permissions", plan.inspection)
            return plan.inspection

    def execute(self, mode: Mode) -> SyncResult:
        def prepare() -> Plan:
            plan = self._inspect()
            if plan.inspection.error or (plan.inspection.findings and mode is Mode.STRICT):
                plan = Plan(plan.inspection, {}, "bloque")
            self._record(
                "connaissances.decision_admission",
                plan.inspection,
                outcome="autorisee" if plan.status == "synchronise" else "bloquee",
            )
            return plan

        with self.tracer.span("connaissances.synchronisation", ""):
            return self.catalog.reconcile(prepare)

    def current_entries(self) -> Mapping[str, Entry]:
        plan = self._inspect()
        if plan.inspection.error:
            raise InputError(plan.inspection.error)
        return plan.entries

    def _inspect(self) -> Plan:
        try:
            docs = self.source.read()
            directory = self.directory.read()
        except InputError as error:
            return Plan(Inspection(error=str(error)), {}, "bloque")
        entries: dict[str, Entry] = {}
        findings: list[Finding] = []
        for doc in docs:
            issues = review(doc, directory)
            if issues:
                findings.extend(issues)
            else:
                readers = frozenset(
                    reader for group in doc.groups for reader in directory.groups[group].readers
                )
                entries[doc.id] = Entry(doc, readers)
        return Plan(Inspection(len(docs), tuple(findings)), entries, "synchronise")

    def _record(self, action: str, report: Inspection, *, outcome: str | None = None) -> None:
        self.journal.record(
            action,
            "",
            outcome=outcome or report.status,
            details={"documents": report.documents, "anomalies": len(report.findings)},
        )
