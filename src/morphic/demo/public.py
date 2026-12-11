"""API publique du générateur de démonstration et de l'injection dans les ERP."""

from morphic.demo.application.generate import (
    GenerateDemoGroup,
    GenerationReport,
    OutputNotOwnedError,
)
from morphic.demo.application.inject import (
    DatasetNotFoundError,
    ErpInjectionError,
    InjectDemoGroup,
    InjectionResult,
)
from morphic.demo.application.ports import DatasetReader, DatasetWriter, ErpInjector
from morphic.demo.domain.defect_rates import InvalidDefectRatesError
from morphic.demo.domain.documents import DefectKind
from morphic.demo.domain.profiles import PROFILES, UnknownProfileError

__all__ = [
    "PROFILES",
    "DatasetNotFoundError",
    "DatasetReader",
    "DatasetWriter",
    "DefectKind",
    "ErpInjectionError",
    "ErpInjector",
    "GenerateDemoGroup",
    "GenerationReport",
    "InjectDemoGroup",
    "InjectionResult",
    "InvalidDefectRatesError",
    "OutputNotOwnedError",
    "UnknownProfileError",
]
