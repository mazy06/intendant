"""Erreurs du journal d'audit."""

from __future__ import annotations


class AuditLogError(RuntimeError):
    """Journal illisible ou non inscriptible : l'action auditée doit échouer avec lui."""
