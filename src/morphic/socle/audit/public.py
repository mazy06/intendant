"""API publique du journal d'audit, pour la racine de composition et les adaptateurs."""

from morphic.socle.audit.application.errors import AuditLogError
from morphic.socle.audit.application.ports import AuditLog, Clock
from morphic.socle.audit.application.use_cases import AuditRecorder, VerifyAuditLog
from morphic.socle.audit.domain.journal import (
    GENESIS_HASH,
    AuditEntry,
    AuditEvent,
    ChainReport,
    CorruptRecord,
    InvalidAuditEntryError,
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
]
