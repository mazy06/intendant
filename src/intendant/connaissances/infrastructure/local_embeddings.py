"""Adaptateur CPU pour un modèle Sentence Transformers ONNX déjà installé."""

from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property, lru_cache
from importlib import import_module
from pathlib import Path
from typing import Any

from intendant.connaissances.application.results import InputError

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


@lru_cache(maxsize=2)
def _load_model(directory: Path) -> Any:
    if not (directory / "model_optimized.onnx").is_file():
        raise InputError("poids locaux MiniLM manquants")
    try:
        factory = import_module("fastembed").TextEmbedding
        return factory(
            MODEL_NAME,
            specific_model_path=str(directory),
            local_files_only=True,
            providers=["CPUExecutionProvider"],
            threads=2,
        )
    except Exception:
        raise InputError(
            "modèle local illisible : vérifiez le dossier et l'extra connaissances"
        ) from None


@dataclass(frozen=True)
class LocalEmbeddings:
    directory: Path

    @cached_property
    def _model(self) -> Any:
        return _load_model(self.directory.resolve())

    def passages(self, texts: Sequence[str]) -> tuple[tuple[float, ...], ...]:
        try:
            return tuple(tuple(float(value) for value in row) for row in self._model.embed(texts))
        except InputError:
            raise
        except Exception:
            raise InputError("l'encodage local des passages a échoué") from None

    def query(self, text: str) -> tuple[float, ...]:
        [vector] = self.passages((text,))
        return vector
