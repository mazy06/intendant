"""Erreurs de la couche application du contexte organisation."""

from __future__ import annotations


class OrganisationError(Exception):
    """Base des erreurs du contexte organisation."""


class UnknownOrgUnitError(OrganisationError):
    """L'UO demandée n'existe pas dans le pack."""


class PackUnreadableError(OrganisationError):
    """Un fichier du pack est absent, illisible ou n'a pas la forme attendue."""


class SecretNotFoundError(OrganisationError):
    """Un secret référencé n'existe pas ou n'est pas accessible.

    Le message cite la référence (`env://NOM`), jamais une valeur ni la réponse brute du coffre.
    """


class MissingSecretsError(OrganisationError):
    """La configuration d'exécution d'une UO référence des secrets introuvables."""

    def __init__(self, references: list[str]) -> None:
        self.references = references
        super().__init__(f"secrets introuvables : {', '.join(references)}")


class DirectoryNotImportedError(OrganisationError):
    """Aucun annuaire n'a encore été importé pour ce pack."""


class UnknownMemberError(OrganisationError):
    """Aucun membre actif de l'annuaire n'a cet identifiant de connexion."""


class InvalidPackError(OrganisationError):
    """Le pack est invalide : aucune configuration d'exécution n'en est tirée."""


class AuditUnavailableError(OrganisationError):
    """Le journal d'audit refuse l'écriture : l'action sensible n'a pas lieu sans lui."""


class AccessDeniedError(OrganisationError):
    """L'utilisateur n'a pas le droit de consulter cette UO (hors de son périmètre)."""
