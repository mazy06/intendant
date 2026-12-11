"""API publique du générateur de démonstration et de l'injection dans les ERP."""

from intendant.demo.application.generate import (
    GenerateDemoGroup,
    GenerationReport,
    OutputNotOwnedError,
)
from intendant.demo.application.inject import (
    DatasetNotFoundError,
    ErpInjectionError,
    InjectDemoGroup,
    InjectionResult,
)
from intendant.demo.application.ports import DatasetReader, DatasetWriter, ErpInjector
from intendant.demo.domain.defect_rates import InvalidDefectRatesError
from intendant.demo.domain.documents import DefectKind
from intendant.demo.domain.profiles import PROFILES, UnknownProfileError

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
