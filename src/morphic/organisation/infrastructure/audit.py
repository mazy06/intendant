"""Adaptateur du port `AuditTrail` vers le journal d'audit du socle."""

from __future__ import annotations

from collections.abc import Mapping

from morphic.organisation.application.errors import AuditUnavailableError
from morphic.socle.audit.public import AuditLogError, AuditRecorder, InvalidAuditEntryError


class SocleAuditTrail:
    """Traduit l'échec du journal en erreur du contexte : l'action échoue, proprement."""

    def __init__(self, recorder: AuditRecorder) -> None:
        self._recorder = recorder

    def record(
        self,
        action: str,
        org_unit: str,
        *,
        outcome: str,
        details: Mapping[str, int] | None = None,
    ) -> None:
        try:
            self._recorder.record(action, org_unit, outcome=outcome, details=details)
        except AuditLogError as error:
            raise AuditUnavailableError(f"journal d'audit indisponible : {error}") from error
        except InvalidAuditEntryError as error:
            # Le plus souvent un MORPHIC_ACTOR hors format : le message nomme le champ.
            raise AuditUnavailableError(f"événement d'audit refusé : {error}") from error
