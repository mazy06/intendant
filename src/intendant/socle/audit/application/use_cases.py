"""Cas d'usage du journal d'audit : enregistrer un événement, vérifier la chaîne."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace

from intendant.socle.audit.application.ports import AuditLog, Clock
from intendant.socle.audit.domain.journal import AuditEntry, ChainReport, verify_chain


@dataclass(frozen=True, slots=True)
class AuditRecorder:
    """Enregistre les actions d'un acteur pour un produit, fixés par la racine de composition.

    L'audit n'a pas d'interrupteur : si le journal échoue, `record` lève `AuditLogError`
    et l'action auditée échoue avec lui.
    """

    log: AuditLog
    clock: Clock
    actor: str
    product: str

    def for_product(self, product: str) -> AuditRecorder:
        """Même journal et même acteur, pour un autre produit (une passerelle en sert plusieurs)."""
        return replace(self, product=product)

    def record(
        self,
        action: str,
        org_unit: str,
        *,
        outcome: str,
        details: Mapping[str, int] | None = None,
        resource: str = "",
    ) -> None:
        entry = AuditEntry(
            actor=self.actor,
            org_unit=org_unit,
            product=self.product,
            action=action,
            outcome=outcome,
            details=tuple(sorted((details or {}).items())),
            resource=resource,
        )
        self.log.append(entry, self.clock.now())


@dataclass(frozen=True, slots=True)
class VerifyAuditLog:
    log: AuditLog

    def execute(self, anchor: str | None = None) -> ChainReport:
        """`anchor` : hash d'une tête notée hors du journal (SIEM, ticket de conformité)."""
        return verify_chain(self.log.records(), anchor)
