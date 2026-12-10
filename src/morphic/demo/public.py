"""API publique du générateur de démonstration."""

from morphic.demo.application.generate import (
    GenerateDemoGroup,
    GenerationReport,
    OutputNotOwnedError,
)
from morphic.demo.application.ports import DatasetWriter
from morphic.demo.domain.defect_rates import InvalidDefectRatesError
from morphic.demo.domain.documents import DefectKind
from morphic.demo.domain.profiles import PROFILES, UnknownProfileError

__all__ = [
    "PROFILES",
    "DatasetWriter",
    "DefectKind",
    "GenerateDemoGroup",
    "GenerationReport",
    "InvalidDefectRatesError",
    "OutputNotOwnedError",
    "UnknownProfileError",
]
