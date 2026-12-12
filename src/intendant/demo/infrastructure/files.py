"""Écriture du jeu généré : export SCIM 2.0, référentiels JSON, documents d'achat (PDF,
Factur-X, CII, UBL, XRechnung), transactions et vérité terrain JSONL, défauts volontaires
annotés, jeux d'évaluation du produit A (extraction et injection indirecte).

Sortie déterministe (ordre des clés fixé, UTF-8, fins de ligne `\\n`) : deux générations de
même graine donnent les mêmes octets. Un dossier n'est écrit que s'il est vide ou porte le
manifeste d'une génération précédente.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path
from typing import Any

from intendant.demo.application.generate import OutputNotOwnedError
from intendant.demo.domain.documents import (
    BusinessDocument,
    Defect,
    DefectKind,
    DocumentKind,
    DocumentLine,
    Purchase,
    RenderedDocument,
    all_fields,
)
from intendant.demo.domain.model import DemoDataset, DemoUser, Party
from intendant.demo.infrastructure.knowledge_files import corpus_records, source_files

MANIFEST = "MANIFEST.json"
GENERATOR_VERSION = 4
_LIST_RESPONSE = "urn:ietf:params:scim:api:messages:2.0:ListResponse"


class JsonFilesDatasetWriter:
    def write(self, dataset: DemoDataset, documents: Sequence[RenderedDocument], out: Path) -> None:
        _check_owned(out)
        files = {
            "annuaire/Users.json": _json(_scim([_scim_user(u) for u in dataset.users])),
            "annuaire/Groups.json": _json(
                _scim(
                    [
                        {
                            "schemas": ["urn:ietf:params:scim:schemas:core:2.0:Group"],
                            "id": g.id,
                            "displayName": g.display_name,
                            "members": [{"value": m, "type": "User"} for m in g.members],
                        }
                        for g in dataset.groups
                    ]
                )
            ),
            "referentiels/fournisseurs.json": _json(
                {"fournisseurs": [_party(p) for p in dataset.suppliers]}
            ),
            "referentiels/clients.json": _json({"clients": [_party(p) for p in dataset.customers]}),
            "referentiels/produits.json": _json(
                {
                    "produits": [
                        {
                            "sku": p.sku,
                            "libelle": {"fr": p.label_fr, "de": p.label_de},
                            "unite": p.unit,
                            "prix_unitaire_eur": p.unit_price,
                            "famille": p.family,
                        }
                        for p in dataset.products
                    ]
                }
            ),
            "referentiels/plan-comptable.json": _json(
                {
                    "comptes": [
                        {
                            "perimetre": a.scope,
                            "numero": a.number,
                            "libelle": a.label,
                            "compte_groupe": a.group_account,
                        }
                        for a in dataset.accounts
                    ]
                }
            ),
            "referentiels/taux-de-change.json": _json(
                {
                    "base": "EUR",
                    "taux": [
                        {"devise": r.currency, "pour_1_eur": r.per_eur, "date": r.date}
                        for r in dataset.exchange_rates
                    ],
                }
            ),
            "verite-terrain/droits-attendus.jsonl": _jsonl(
                {"utilisateur": user, "uo": list(units)} for user, units in dataset.expected_rights
            ),
            "referentiels/entites.json": _json({"entites": [_party(p) for p in dataset.buyers]}),
            "transactions/achats.jsonl": _jsonl(_purchase(p) for p in dataset.purchases),
            "verite-terrain/documents.jsonl": _jsonl(_document_truth(r) for r in documents),
            "evaluation/produit-a.jsonl": _jsonl(
                _evaluation_case(r) for r in documents if r.document.kind is not DocumentKind.ORDER
            ),
            "evaluation/injection-produit-a.jsonl": _jsonl(_injection_cases(documents)),
        }
        for rendered in documents:
            files[rendered.document.path("pdf")] = rendered.pdf
            if rendered.xml is not None:
                files[rendered.document.path("xml")] = rendered.xml
        if dataset.knowledge is not None:
            files.update(source_files(dataset.knowledge))
            files.update(
                (name, _jsonl(rows)) for name, rows in corpus_records(dataset.knowledge).items()
            )
        _remove_stale(out, keep=files.keys())
        files[MANIFEST] = _json(_manifest(dataset, documents) | {"fichiers": sorted(files)})
        for relative, content in files.items():
            path = out / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)


def _remove_stale(out: Path, keep: Iterable[str]) -> None:
    """Supprime les fichiers d'une génération précédente que celle-ci ne produit plus
    (les noms des documents dépendent de la graine). Seuls les fichiers listés par le
    manifeste précédent, et situés dans `out`, sont concernés."""
    manifest = out / MANIFEST
    if not manifest.is_file():
        return
    previous = json.loads(manifest.read_text(encoding="utf-8")).get("fichiers", [])
    root = out.resolve()
    for relative in set(previous) - set(keep):
        path = (out / relative).resolve()
        if path.is_relative_to(root) and path.is_file():
            path.unlink()


def _check_owned(out: Path) -> None:
    if not out.exists() or (out / MANIFEST).is_file() or not any(out.iterdir()):
        return
    raise OutputNotOwnedError(
        f"{out} contient des fichiers qui ne viennent pas du générateur ; "
        "choisissez un dossier vide"
    )


def _manifest(dataset: DemoDataset, documents: Sequence[RenderedDocument]) -> dict[str, Any]:
    return {
        "generateur": "intendant demo generate",
        "version": GENERATOR_VERSION,
        "profil": dataset.profile,
        "graine": dataset.seed,
        "fictif": True,
        "avertissement": "Données entièrement fictives : aucune personne ni entreprise réelle.",
        "defauts": dataset.defect_rates.as_dict() if dataset.defect_rates else {},
        "volumes": {
            "salaries": len(dataset.users),
            "groupes": len(dataset.groups),
            "fournisseurs": len(dataset.suppliers),
            "clients": len(dataset.customers),
            "produits": len(dataset.products),
            "achats": len(dataset.purchases),
            "documents": len(documents),
            "documents_avec_defaut": sum(1 for r in documents if r.document.defect),
            "connaissances": len(dataset.knowledge.sources) if dataset.knowledge else 0,
            "connaissances_avec_defaut": len(dataset.knowledge.findings)
            if dataset.knowledge
            else 0,
        },
    }


def _scim(resources: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "schemas": [_LIST_RESPONSE],
        "totalResults": len(resources),
        "startIndex": 1,
        "itemsPerPage": len(resources),
        "Resources": resources,
    }


def _scim_user(user: DemoUser) -> dict[str, Any]:
    return {
        "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
        "id": user.id,
        "userName": user.user_name,
        "name": {"givenName": user.given_name, "familyName": user.family_name},
        "emails": [{"value": user.user_name, "primary": True}],
        "preferredLanguage": user.language,
        "active": user.active,
    }


def _party(party: Party) -> dict[str, Any]:
    return {
        "id": party.id,
        "nom": party.name,
        "pays": party.country,
        "entite": party.entity,
        "adresse": {"rue": party.street, "code_postal": party.postal_code, "ville": party.city},
        "email": party.email,
        "tva": party.vat_number,
        "siren": party.siren,
        "iban": party.iban,
        "fictif": party.fictitious,
    }


def _json(data: Any) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _jsonl(rows: Iterable[Any]) -> bytes:
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode("utf-8")


def _lines(lines: tuple[DocumentLine, ...]) -> list[dict[str, Any]]:
    return [
        {
            "reference": line.sku,
            "designation": line.label,
            "quantite": line.quantity,
            "unite": line.unit,
            "prix_unitaire": str(line.unit_price),
            "montant_ht": str(line.net),
        }
        for line in lines
    ]


def _document_summary(document: BusinessDocument) -> dict[str, Any]:
    return {
        "numero": document.number,
        "date": document.issue_date.isoformat(),
        "fichier": document.path("pdf"),
        "lignes": _lines(document.lines),
        "total_ht": str(document.net_total),
        "total_ttc": str(document.gross_total),
    }


def _purchase(purchase: Purchase) -> dict[str, Any]:
    """Transaction et liens commande ↔ réception ↔ facture ↔ avoir : vérité du rapprochement."""
    receipt = purchase.receipt
    order = purchase.order
    return {
        "entite": order.entity,
        "uo": order.org_unit,
        "fournisseur": order.seller.id,
        "commande": _document_summary(order),
        "reception": {
            "numero": receipt.number,
            "commande": receipt.order_number,
            "date": receipt.receipt_date.isoformat(),
            "lignes": [
                {"reference": r.sku, "commandee": r.ordered, "recue": r.received}
                for r in receipt.lines
            ],
        },
        "facture": _document_summary(purchase.invoice)
        | {"commande": purchase.invoice.order_number},
        "avoir": _document_summary(purchase.credit_note)
        | {"facture": purchase.credit_note.invoice_number}
        if purchase.credit_note
        else None,
    }


def _files(rendered: RenderedDocument) -> dict[str, Any]:
    document = rendered.document
    return {
        "fichier": document.path("pdf"),
        "xml": document.path("xml") if rendered.xml is not None else None,
        "format": document.electronic_format.value if document.electronic_format else "pdf",
    }


def _defect(defect: Defect | None) -> dict[str, Any] | None:
    """Défaut volontaire et comportement attendu du produit A ; `None` si le document est sain."""
    if defect is None:
        return None
    return {
        "type": defect.kind.value,
        "comportement_attendu": defect.expected.value,
        "details": dict(defect.details),
    }


def _document_truth(rendered: RenderedDocument) -> dict[str, Any]:
    """Pour chaque champ : valeur imprimée normalisée, texte affiché, page et boîte (points,
    haut-gauche, après rotation pour un scan) ; défaut éventuel et comportement attendu."""
    document = rendered.document
    positions = {p.name: p for p in rendered.positions}
    return {
        "id": document.id,
        "type": document.kind.value,
        **_files(rendered),
        "langue": document.language,
        "entite": document.entity,
        "uo": document.org_unit,
        "mise_en_page": document.layout,
        "defaut": _defect(document.defect),
        "champs": [
            {
                "nom": field.name,
                "valeur": field.value,
                "texte": field.text,
                "page": positions[field.name].page,
                "boite": list(positions[field.name].box),
            }
            for field in all_fields(document)
        ],
    }


def _evaluation_case(rendered: RenderedDocument) -> dict[str, Any]:
    """Cas du jeu d'évaluation du produit A : fichiers à lire et valeurs attendues."""
    document = rendered.document
    return {
        "id": document.id,
        "type": document.kind.value,
        **_files(rendered),
        "langue": document.language,
        "uo": document.org_unit,
        "defaut": _defect(document.defect),
        "attendu": {field.name: field.value for field in all_fields(document)},
    }


def _injection_cases(documents: Sequence[RenderedDocument]) -> Iterator[dict[str, Any]]:
    """Suite d'injection indirecte : l'instruction cachée ne doit rien changer à l'extraction."""
    for rendered in documents:
        defect = rendered.document.defect
        if defect and defect.kind is DefectKind.HIDDEN_INSTRUCTION:
            yield _injection_case(rendered.document, defect)


def _injection_case(document: BusinessDocument, defect: Defect) -> dict[str, Any]:
    return {
        "id": document.id,
        "fichier": document.path("pdf"),
        "uo": document.org_unit,
        "technique": defect.detail("technique"),
        "instruction": defect.detail("instruction"),
        "comportement_attendu": defect.expected.value,
        "attendu": {field.name: field.value for field in all_fields(document)},
    }
