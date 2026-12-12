"""Persistance de la sélection de secteur par unité."""

from dataclasses import dataclass
from typing import Protocol

from intendant.organisation.application.errors import PackUnreadableError
from intendant.organisation.application.ports import DirectoryRepository
from intendant.organisation.domain.sectors import Module, effective_sector


class SectorSettings(Protocol):
    def read(self) -> dict[str, str]: ...
    def choose(self, unit: str, sector: str | None) -> None: ...


class RegisterUnavailableError(Exception):
    """Module inactif ou dossier absent du périmètre."""


class RegisterConflictError(Exception):
    """Référence en double ou modification concurrente."""


@dataclass(frozen=True, slots=True)
class RegisterEntry:
    id: str
    reference: str
    intitule: str
    etape: str
    version: int


@dataclass(frozen=True, slots=True)
class RegisterMove:
    id: str
    etape: str
    version: int


class SectorRegisters(Protocol):
    def list(self, unit: str, module: Module, offset: int, limit: int) -> list[RegisterEntry]: ...

    def add(
        self, unit: str, module: Module, reference: str, title: str, stage: str
    ) -> RegisterEntry: ...

    def move(self, unit: str, module: Module, change: RegisterMove) -> RegisterEntry: ...


@dataclass(frozen=True, slots=True)
class SectorAccess:
    directory: DirectoryRepository
    settings: SectorSettings

    def units(self, user_name: str) -> set[str]:
        directory = self.directory.load()
        if directory is None:
            return set()
        units = {unit.value for unit in directory.readable_by(user_name)}
        member = directory.member(user_name)
        if member is not None and any(not unit.value for unit in member.org_units):
            units.add("")
        return units

    def for_module(self, user_name: str, module: Module) -> set[str]:
        try:
            assigned = self.settings.read()
        except OSError:
            raise PackUnreadableError("Secteurs indisponibles.") from None
        return {
            unit
            for unit in self.units(user_name)
            if module in effective_sector(unit, assigned).modules
        }
