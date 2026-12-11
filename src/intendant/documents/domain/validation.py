"""Décision au seuil de confiance, à partir de la pièce et de ses contrôles."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from intendant.documents.domain.document_type import AutoLimits, DocumentType
from intendant.documents.domain.extraction import field_leaves

_MONEY = re.compile(r"-?[0-9]{1,14}(?:[.][0-9]{1,2})?")


@dataclass(frozen=True, slots=True)
class ValidationPlan:
    confidence: float | None
    threshold: float
    reasons: tuple[str, ...]

    @property
    def automatic(self) -> bool:
        return not self.reasons


def plan_for(
    piece: Mapping[str, Any], kind: DocumentType | None, limits: AutoLimits | None
) -> ValidationPlan:
    fields = piece.get("champs", {})
    confidence = _confidence(fields, piece.get("preuves", {}))
    if kind is None:
        return ValidationPlan(confidence, 1, ("type_inconnu",))
    threshold = max(kind.auto_validate_threshold, limits.auto_validate_threshold if limits else 1)
    ceiling = min(kind.max_auto_amount, limits.max_auto_amount if limits else 0)
    reasons = list(piece.get("revues", ()))
    checks = piece.get("controles", ())
    if (
        piece.get("bilan_controles") != "conforme"
        or not any(row.get("statut") == "conforme" for row in checks)
        or any(row.get("statut") in {"anomalie", "indisponible"} for row in checks)
    ):
        reasons.append("controles_a_revoir")
        reasons.extend(
            row["motif"]
            for row in checks
            if row.get("statut") in {"anomalie", "indisponible"} and row.get("motif")
        )
    if confidence is None or confidence < threshold:
        reasons.append("confiance_insuffisante")
    amount = amount_for(fields, kind)
    if (
        amount is None
        or fields.get("devise") != "EUR"
        or ceiling <= 0
        or amount > Decimal(str(ceiling))
    ):
        reasons.append("montant_hors_plafond")
    return ValidationPlan(confidence, threshold, tuple(dict.fromkeys(reasons)))


def amount_for(fields: Mapping[str, Any], kind: DocumentType) -> Decimal | None:
    field = "total_ht" if kind.canonical == "bon_de_commande" else "total_ttc"
    value = fields.get(field, fields.get("montant_ttc"))
    return abs(Decimal(value)) if isinstance(value, str) and _MONEY.fullmatch(value) else None


def _confidence(fields: Mapping[str, Any], proofs: Mapping[str, Any]) -> float | None:
    scores = []
    leaves = (leaf for name, value in fields.items() for leaf in field_leaves(value, name))
    for path, _ in leaves:
        proof = proofs.get(path, {})
        if proof.get("origine") == "xml":
            scores.append(1.0)
            continue
        score = proof.get("confiance")
        if type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 1:
            return None
        if not proof.get("zones"):
            return None
        scores.append(float(score))
    return min(scores, default=None)
