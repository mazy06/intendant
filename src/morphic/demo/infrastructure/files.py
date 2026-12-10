"""Écriture du jeu généré : export SCIM 2.0, référentiels JSON, vérité terrain JSONL.

Sortie déterministe (ordre des clés fixé, UTF-8, fins de ligne `\\n`) : deux générations de
même graine donnent les mêmes octets. Un dossier n'est écrit que s'il est vide ou porte le
manifeste d'une génération précédente.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from morphic.demo.application.generate import OutputNotOwnedError
from morphic.demo.domain.model import DemoDataset, DemoUser, Party

MANIFEST = "MANIFEST.json"
GENERATOR_VERSION = 1
_LIST_RESPONSE = "urn:ietf:params:scim:api:messages:2.0:ListResponse"


class JsonFilesDatasetWriter:
    def write(self, dataset: DemoDataset, out: Path) -> None:
        _check_owned(out)
        files = {
            MANIFEST: _json(_manifest(dataset)),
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
        }
        for relative, content in files.items():
            path = out / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)


def _check_owned(out: Path) -> None:
    if not out.exists() or (out / MANIFEST).is_file() or not any(out.iterdir()):
        return
    raise OutputNotOwnedError(
        f"{out} contient des fichiers qui ne viennent pas du générateur ; "
        "choisissez un dossier vide"
    )


def _manifest(dataset: DemoDataset) -> dict[str, Any]:
    return {
        "generateur": "morphic demo generate",
        "version": GENERATOR_VERSION,
        "profil": dataset.profile,
        "graine": dataset.seed,
        "fictif": True,
        "avertissement": "Données entièrement fictives : aucune personne ni entreprise réelle.",
        "volumes": {
            "salaries": len(dataset.users),
            "groupes": len(dataset.groups),
            "fournisseurs": len(dataset.suppliers),
            "clients": len(dataset.customers),
            "produits": len(dataset.products),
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
