"""Choix de la source surveillée pour une unité."""

from dataclasses import dataclass
from typing import Literal, Protocol

IntakeKind = Literal["dossier", "google-drive", "sharepoint", "onedrive", "sftp"]
BrowsableIntake = Literal["dossier", "sftp"]
INTAKE_SOURCE = "synchronisation"
LOCAL_IMPORT_SOURCE = "import-local"
LOCAL_IMPORT_MAX_BYTES = 20 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class IntakeChoice:
    type: IntakeKind
    cible: str
    dossier: str | None = None


@dataclass(frozen=True, slots=True)
class IntakeProfile:
    id: str
    nom: str
    type: IntakeKind
    racine: str | None = None


@dataclass(frozen=True, slots=True)
class IntakeFolder:
    nom: str
    relatif: str


@dataclass(frozen=True, slots=True)
class IntakeFolders:
    chemin: str
    dossier: str
    dossiers: list[IntakeFolder]


class IntakePreferences(Protocol):
    def profiles(self, unit: str) -> list[IntakeProfile]: ...
    def read(self, unit: str) -> IntakeChoice | None: ...
    def choose(self, unit: str, choice: IntakeChoice) -> None: ...
    def browse(
        self, unit: str, kind: BrowsableIntake, profile_id: str, folder: str
    ) -> IntakeFolders: ...
