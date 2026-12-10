"""API publique du générateur de démonstration."""

from morphic.demo.application.generate import (
    GenerateDemoGroup,
    GenerationReport,
    OutputNotOwnedError,
)
from morphic.demo.application.ports import DatasetWriter
from morphic.demo.domain.profiles import PROFILES, UnknownProfileError

__all__ = [
    "PROFILES",
    "DatasetWriter",
    "GenerateDemoGroup",
    "GenerationReport",
    "OutputNotOwnedError",
    "UnknownProfileError",
]
