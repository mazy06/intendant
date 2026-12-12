"""API publique du journal d'audit, pour la racine de composition et les adaptateurs."""

from intendant.socle.audit.application.errors import AuditLogError
from intendant.socle.audit.application.ports import AuditLog, Clock
from intendant.socle.audit.application.use_cases import AuditRecorder, VerifyAuditLog
from intendant.socle.audit.domain.journal import (
    GENESIS_HASH,
    AuditEntry,
    AuditEvent,
    ChainReport,
    CorruptRecord,
    InvalidAuditEntryError,
    verify_chain,
)

__all__ = [
    "GENESIS_HASH",
    "AuditEntry",
    "AuditEvent",
    "AuditLog",
    "AuditLogError",
    "AuditRecorder",
    "ChainReport",
    "Clock",
    "CorruptRecord",
    "InvalidAuditEntryError",
    "VerifyAuditLog",
    "verify_chain",
]
