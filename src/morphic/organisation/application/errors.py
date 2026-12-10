"""Erreurs de la couche application du contexte organisation."""

from __future__ import annotations


class OrganisationError(Exception):
    """Base des erreurs du contexte organisation."""


class UnknownOrgUnitError(OrganisationError):
    """L'UO demandée n'existe pas dans le pack."""


class PackUnreadableError(OrganisationError):
    """Un fichier du pack est absent, illisible ou n'a pas la forme attendue."""
