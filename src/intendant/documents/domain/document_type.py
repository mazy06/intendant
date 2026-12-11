"""Type de document déclaré dans le pack : champs, contrôles, seuils, action et circuit.

Le domaine lit la configuration effective d'une UO (`products.documents.types`) et vérifie
les règles du produit que la fusion ne peut pas exprimer : règle fixe de l'IBAN, paliers du
circuit, champs du modèle canonique. Le JSON Schema des champs est vérifié par un port de
la couche application (bibliothèque jsonschema, hors du domaine).
"""

from __future__ import annotations

import itertools
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Any

from intendant.shared_kernel.documents import CANONICAL_MODELS


class Control(StrEnum):
    """Catalogue fermé des contrôles déterministes ; leur exécution relève de S17."""

    CONSISTENT_TOTALS = "totaux_coherents"
    SIREN_FORMAT = "format_siren"
    VAT_NUMBER_FORMAT = "format_tva_intracom"
    IBAN_FORMAT = "format_iban"
    VALID_DATE = "date_valide"
    DUPLICATE = "doublon"


class HumanReview(StrEnum):
    """Situations qui passent toujours par un humain, quelle que soit la confiance."""

    IBAN_CHANGE = "changement_iban"
    UNKNOWN_SUPPLIER = "fournisseur_inconnu"
    LIKELY_DUPLICATE = "doublon_probable"
    # Posée par la lecture d'une Factur-X dont le PDF visible diffère du XML (S15).
    PDF_XML_MISMATCH = "incoherence_pdf_xml"


class Action(StrEnum):
    ERP_DRAFT = "brouillon_erp"
    CSV_EXPORT = "export_csv"
    NONE = "aucune"


REQUIRED = ("label", "fields", "controls", "human_review_always", "action", "approval")
FIXED_REVIEWS = (HumanReview.IBAN_CHANGE,)


@dataclass(frozen=True, slots=True)
class ApprovalTier:
    """Jusqu'à `up_to` inclus (sans limite si `None`), les rôles valident dans l'ordre."""

    up_to: float | None
    roles: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DocumentType:
    name: str
    label: str
    fields: Mapping[str, Any]
    controls: tuple[Control, ...]
    human_review_always: tuple[HumanReview, ...]
    auto_validate_threshold: float
    max_auto_amount: float
    action: Action
    approval: tuple[ApprovalTier, ...]
    canonical: str | None = None

    def approvers_for(self, amount: float | Decimal) -> tuple[str, ...]:
        """Rôles du premier palier qui couvre le montant (le dernier n'a pas de limite)."""
        total = Decimal(str(amount))
        return next(
            t.roles for t in self.approval if t.up_to is None or total <= Decimal(str(t.up_to))
        )


@dataclass(frozen=True, slots=True)
class TypeProblem:
    document_type: str
    parameter: str
    reason: str

    def __str__(self) -> str:
        return f"{self.document_type}.{self.parameter} : {self.reason}"


# Valeurs prudentes d'un type qui ne fixe ni plafond ni seuil : rien ne se valide sans humain.
DEFAULT_MAX_AUTO_AMOUNT = 0
DEFAULT_THRESHOLD = 1.0


@dataclass(frozen=True, slots=True)
class AutoLimits:
    """Plafond et seuil de validation automatique de l'UO (`products.documents`) : aucun
    type ne peut valider sans humain plus largement que son UO."""

    max_auto_amount: float
    auto_validate_threshold: float


@dataclass(frozen=True, slots=True)
class DeclaredTypes:
    """Types déclarés dans la configuration effective d'une UO, avant vérification.

    `origins` : chemin d'une valeur feuille relatif à `products.documents.types`
    (`facture.max_auto_amount`) vers le fichier du pack qui l'a fixée.
    """

    types: Mapping[str, Any]
    origins: Mapping[str, str] = field(default_factory=dict)
    sources: tuple[str, ...] = ()  # fichiers du pack, de la base du produit vers la feuille
    limits: AutoLimits | None = None

    def origin(self, path: str) -> str | None:
        """Fichier qui a fixé la valeur ; pour une section (les champs d'un type), le plus bas
        des fichiers qui y ont fixé une valeur. `None` si rien n'est déclaré."""
        if path in self.origins:
            return self.origins[path]
        found = sorted({s for p, s in self.origins.items() if p.startswith(f"{path}.")})
        rank = {source: index for index, source in enumerate(self.sources)}
        return max(found, key=lambda source: rank.get(source, -1), default=None)


class _InvalidError(Exception):
    def __init__(self, parameter: str, reason: str) -> None:
        super().__init__(reason)
        self.parameter = parameter
        self.reason = reason


def read_document_types(
    declared: Mapping[str, Any], limits: AutoLimits | None = None
) -> tuple[tuple[DocumentType, ...], tuple[TypeProblem, ...]]:
    """Types valides, triés par nom, et problèmes des autres. Complexité : O(T x P) pour
    T types de P paramètres."""
    types: list[DocumentType] = []
    problems: list[TypeProblem] = []
    for name in sorted(declared):
        found = _problems(name, declared[name], limits)
        if found:
            problems += found
        else:
            types.append(_document_type(name, declared[name]))
    return tuple(types), tuple(problems)


def _problems(name: str, values: Mapping[str, Any], limits: AutoLimits | None) -> list[TypeProblem]:
    missing = [TypeProblem(name, p, "paramètre obligatoire manquant") for p in sorted(REQUIRED)]
    missing = [m for m in missing if m.parameter not in values]
    if missing:
        return missing
    problems = []
    for check in (_check_controls, _check_reviews, _check_approval, _check_canonical):
        try:
            check(values)
        except _InvalidError as invalid:
            problems.append(TypeProblem(name, invalid.parameter, invalid.reason))
    if limits is not None:
        problems += [TypeProblem(name, *found) for found in _limit_problems(values, limits)]
    return problems


def _limit_problems(values: Mapping[str, Any], limits: AutoLimits) -> list[tuple[str, str]]:
    ceiling = values.get("max_auto_amount", DEFAULT_MAX_AUTO_AMOUNT)
    threshold = values.get("auto_validate_threshold", DEFAULT_THRESHOLD)
    found = []
    if ceiling > limits.max_auto_amount:
        found.append(
            (
                "max_auto_amount",
                f"{ceiling} dépasse le plafond de l'UO "
                f"(products.documents.max_auto_amount : {limits.max_auto_amount})",
            )
        )
    if threshold < limits.auto_validate_threshold:
        found.append(
            (
                "auto_validate_threshold",
                f"{threshold} est sous le seuil de l'UO "
                f"(products.documents.auto_validate_threshold : {limits.auto_validate_threshold})",
            )
        )
    return found


def _check_controls(values: Mapping[str, Any]) -> None:
    for control in values["controls"]:
        if control not in set(Control):
            raise _InvalidError(
                "controls", f"contrôle inconnu {control!r}, attendus {sorted(Control)}"
            )


def _check_reviews(values: Mapping[str, Any]) -> None:
    if any(review not in values["human_review_always"] for review in FIXED_REVIEWS):
        raise _InvalidError(
            "human_review_always",
            "un changement d'IBAN passe toujours par un humain (règle fixe du produit)",
        )


def _check_approval(values: Mapping[str, Any]) -> None:
    limits = [tier.get("up_to") for tier in values["approval"]]
    if not limits:
        raise _InvalidError("approval", "au moins un palier est attendu")
    if limits[-1] is not None:
        raise _InvalidError("approval", "le dernier palier ne doit pas avoir de limite")
    bounded = limits[:-1]
    if None in bounded:
        raise _InvalidError("approval", "seul le dernier palier peut être sans limite")
    if any(low >= high for low, high in itertools.pairwise(bounded)):
        raise _InvalidError("approval", "paliers par montant strictement croissant attendus")


def _check_canonical(values: Mapping[str, Any]) -> None:
    model = CANONICAL_MODELS.get(values.get("canonical") or "")
    if model is None:
        return
    fields = values["fields"]
    missing = sorted(model.required - set(fields.get("properties", {})))
    if missing:
        raise _InvalidError(
            "fields", f"champs du modèle canonique {model.name} manquants : {missing}"
        )
    optional = sorted(model.required - set(fields.get("required", [])))
    if optional:
        raise _InvalidError(
            "fields", f"champs du modèle canonique {model.name} non obligatoires : {optional}"
        )


def _document_type(name: str, values: Mapping[str, Any]) -> DocumentType:
    return DocumentType(
        name=name,
        label=str(values["label"]),
        fields=values["fields"],
        controls=tuple(Control(c) for c in values["controls"]),
        human_review_always=tuple(HumanReview(r) for r in values["human_review_always"]),
        auto_validate_threshold=float(values.get("auto_validate_threshold", DEFAULT_THRESHOLD)),
        max_auto_amount=float(values.get("max_auto_amount", DEFAULT_MAX_AUTO_AMOUNT)),
        action=Action(values["action"]),
        approval=_tiers(values["approval"]),
        canonical=values.get("canonical"),
    )


def _tiers(declared: Sequence[Mapping[str, Any]]) -> tuple[ApprovalTier, ...]:
    return tuple(
        ApprovalTier(
            None if tier.get("up_to") is None else float(tier["up_to"]), tuple(tier["roles"])
        )
        for tier in declared
    )
