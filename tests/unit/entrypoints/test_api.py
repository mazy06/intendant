"""API HTTP : erreurs de la configuration effective et commande `intendant serve`."""

from __future__ import annotations

import shutil
from base64 import b64encode
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from typer.testing import CliRunner

from intendant.bootstrap.api import create_app
from intendant.bootstrap.cli import app as cli
from intendant.bootstrap.ingestion import build_ingestion_services, document_store
from intendant.bootstrap.services import build_pack_services, build_scim_source
from intendant.documents.domain.ingestion import IngestionJob, Mime, fingerprint, storage_key
from intendant.documents.entrypoints import http as documents_http
from intendant.socle.identite.infrastructure.jwt_verifier import JwtTokenVerifier
from tests.fakes.oidc import FakeProvider, fake_provider, oidc_env

pytestmark = pytest.mark.unit

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"
BRUNO = "bruno.petit@exemple-industries.test"
CLARA = "clara.weber@exemple-industries.test"
FR_SERVICES = "exemple-france/bu-services"


@pytest.fixture
def pack(tmp_path: Path) -> Path:
    copy = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, copy, ignore=shutil.ignore_patterns(".intendant"))
    return copy


def _client(pack: Path, **env: str) -> TestClient:
    return TestClient(
        create_app({"OTEL_SDK_DISABLED": "true", "INTENDANT_PACK_DIR": str(pack), **env})
    )


@pytest.fixture
def provider() -> Iterator[FakeProvider]:
    with fake_provider() as running:
        yield running


def test_validation_roles_come_from_the_signed_access_token(provider: FakeProvider) -> None:
    env = oidc_env(provider)
    verifier = JwtTokenVerifier(
        env["INTENDANT_OIDC_ISSUER"], env["INTENDANT_OIDC_AUDIENCE"], provider.jwks_url
    )
    assert verifier.verify(provider.token(BRUNO, intendant_roles=["comptable"])).roles == {
        "comptable"
    }
    assert verifier.verify(provider.token(BRUNO, intendant_roles="comptable")).roles == frozenset()
    assert verifier.verify(provider.token(BRUNO, roles=["comptable"])).roles == frozenset()


@pytest.fixture
def imported(pack: Path) -> Path:
    services = build_pack_services(
        pack, {"OTEL_SDK_DISABLED": "true", "INTENDANT_ACTOR": "local:test"}
    )
    services.import_directory.execute(build_scim_source(pack / "annuaire-demo"))
    return pack


def _get(
    pack: Path, provider: FakeProvider, url: str, user: str = BRUNO, **params: str
) -> httpx.Response:
    headers = {"Authorization": f"Bearer {provider.token(user)}"}
    return _client(pack, **oidc_env(provider)).get(url, params=params, headers=headers)


@pytest.fixture
def collected_pieces(imported: Path) -> tuple[list[str], str]:
    env = {"OTEL_SDK_DISABLED": "true"}
    storage = document_store(imported, env)
    ingestion = build_ingestion_services(imported, env)
    try:
        run_ids = []
        content = b"<?xml version='1.0'?><document/>"
        refused = b"<?xml version='1.0'?><!DOCTYPE document><document/>"
        for unit, document in (
            (FR_SERVICES, content),
            ("exemple-deutschland/bu-equipements", content),
            (FR_SERVICES, refused),
        ):
            digest = fingerprint(document)
            key = storage_key(unit, digest)
            storage.put(key, document, Mime.XML)
            run_ids.append(
                ingestion.process.execute(IngestionJob(unit, "depot", digest, key, Mime.XML))
            )
    finally:
        ingestion.close()
    return run_ids, fingerprint(content)[:12]


def test_pieces_recues_lit_les_traitements_persistes_dans_le_perimetre(
    imported: Path, provider: FakeProvider, collected_pieces: tuple[list[str], str]
) -> None:
    run_ids, reference = collected_pieces
    url = "/v1/pieces-recues"
    assert _client(imported, **oidc_env(provider)).get(url).status_code == 401
    result = _get(imported, provider, url)
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    stopped, waiting = result.json()["pieces"]
    assert (stopped["id"], waiting["id"]) == (run_ids[2], run_ids[0])
    assert stopped["statut"] == "arrete"
    assert "XML a été refusé" in stopped["motif"]
    assert [step["statut"] for step in stopped["etapes"]] == [
        "terminee",
        "bloquee",
        "non_executee",
        "non_executee",
    ]
    assert waiting["statut"] == "attente_extraction"
    assert waiting["reference"] == reference
    assert "ni PDF ni image" in waiting["motif"]
    assert [step["statut"] for step in waiting["etapes"]] == [
        "terminee",
        "terminee",
        "en_attente",
        "a_venir",
    ]
    assert _get(imported, provider, url, page="2").json()["pieces"] == []
    assert _get(imported, provider, url, user="inconnu@example.test").json()["pieces"] == []


def test_pieces_recues_filtre_dans_le_perimetre_avant_la_pagination(
    imported: Path,
    provider: FakeProvider,
    collected_pieces: tuple[list[str], str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    url = "/v1/pieces-recues"
    run_ids, ref = collected_pieces
    monkeypatch.setattr(documents_http, "PAGE_SIZE", 1)
    filters = {"reference": f" {ref.upper()} ", "uo": FR_SERVICES, "statut": "attente_extraction"}
    filtered = _get(imported, provider, url, **filters).json()
    assert [piece["id"] for piece in filtered["pieces"]] == [run_ids[0]]
    assert filtered["page_suivante"] is False
    assert FR_SERVICES in filtered["unites"]
    assert "exemple-deutschland/bu-equipements" not in filtered["unites"]
    assert _get(imported, provider, url, **{**filters, "statut": "arrete"}).json()["pieces"] == []
    assert (
        _get(
            imported, provider, url, **{**filters, "uo": "exemple-deutschland/bu-equipements"}
        ).json()["pieces"]
        == []
    )
    assert _get(imported, provider, url, **filters, page="2").json()["pieces"] == []


def test_pieces_recues_se_limitent_au_perimetre_choisi_et_a_ses_sous_unites(
    imported: Path, provider: FakeProvider, collected_pieces: tuple[list[str], str]
) -> None:
    url, admin = "/v1/pieces-recues", "admin@intendant.test"
    run_ids, _ = collected_pieces
    german = _get(imported, provider, url, user=admin, perimetre="exemple-deutschland").json()
    assert [piece["id"] for piece in german["pieces"]] == [run_ids[1]]
    assert german["unites"]
    assert all(unit.startswith("exemple-deutschland") for unit in german["unites"])
    french = _get(imported, provider, url, user=admin, perimetre="exemple-france").json()
    assert {piece["id"] for piece in french["pieces"]} == {run_ids[0], run_ids[2]}
    assert "exemple-deutschland/bu-equipements" not in french["unites"]
    assert len(_get(imported, provider, url, user=admin, perimetre="").json()["pieces"]) == 3
    # Le périmètre restreint, il n'élargit jamais : hors des droits, la liste reste vide.
    assert _get(imported, provider, url, perimetre="exemple-deutschland").json()["pieces"] == []
    # « exemple-france » ne couvre pas une UO homonyme plus longue (« exemple-france-bis »).
    assert _get(imported, provider, url, user=admin, perimetre="exemple-fr").json()["pieces"] == []


def test_local_demo_administrator_reads_both_entities(
    imported: Path, provider: FakeProvider
) -> None:
    admin = "admin@intendant.test"
    listing = _get(imported, provider, "/v1/unites-organisationnelles", user=admin)
    assert listing.status_code == 200
    assert len(listing.json()["unites"]) == 6

    for uo in ("exemple-france", "exemple-deutschland"):
        response = _get(imported, provider, "/v1/configuration-effective", user=admin, uo=uo)
        assert response.status_code == 200
        assert response.json()["uo"] == uo


def test_original_piece_requires_unit_access_and_preserves_bytes(
    imported: Path, provider: FakeProvider
) -> None:
    content = b"<?xml version='1.0'?><!DOCTYPE document><document/>"
    digest = fingerprint(content)
    key = storage_key(FR_SERVICES, digest)
    env = {"OTEL_SDK_DISABLED": "true"}
    document_store(imported, env).put(key, content, Mime.XML)
    ingestion = build_ingestion_services(imported, env)
    try:
        run = ingestion.process.execute(IngestionJob(FR_SERVICES, "depot", digest, key, Mime.XML))
    finally:
        ingestion.close()

    url = f"/v1/pieces-recues/{run}/original"
    assert _client(imported, **oidc_env(provider)).get(url).status_code == 401
    assert _get(imported, provider, url, user=CLARA).status_code == 404
    result = _get(imported, provider, url)
    assert result.status_code == 200
    assert result.content == content
    assert result.headers["content-type"] == "text/plain; charset=utf-8"
    assert result.headers["cache-control"] == "no-store"
    assert result.headers["x-content-type-options"] == "nosniff"


def test_profile_name_is_private_and_does_not_change_account_identity(
    pack: Path, provider: FakeProvider
) -> None:
    url = "/v1/profil/nom"
    env = oidc_env(provider)
    auth = {"Authorization": f"Bearer {provider.token(BRUNO)}"}
    other_auth = {"Authorization": f"Bearer {provider.token(CLARA, subject='another-subject')}"}
    client = _client(pack, **env)
    payload = {"given_name": "  Aïcha  ", "family_name": "Ben Ali"}
    saved = {"given_name": "Aïcha", "family_name": "Ben Ali"}

    assert client.put(url, json=payload).status_code == 401
    assert client.get(url, headers=auth).json() is None
    assert client.put(url, headers=auth, json=payload).json() == saved
    assert (
        client.put(url, headers=auth, json={"given_name": " ", "family_name": ""}).status_code
        == 422
    )
    reopened = _client(pack, **env)
    # Le même sujet retrouve son nom même si son adresse a changé chez le fournisseur.
    changed_email = {"Authorization": f"Bearer {provider.token('autre@exemple.test')}"}
    assert reopened.get(url, headers=changed_email).json() == saved
    assert reopened.get(url, headers=other_auth).json() is None


def test_profile_photo_is_persistent_and_private(pack: Path, provider: FakeProvider) -> None:
    url = "/v1/profil/photo"
    env = oidc_env(provider)
    auth = {"Authorization": f"Bearer {provider.token(BRUNO)}"}
    other_auth = {"Authorization": f"Bearer {provider.token(CLARA, subject='another-subject')}"}
    client = _client(pack, **env)
    with BytesIO() as data:
        Image.new("RGB", (16, 16)).save(data, format="JPEG")
        photo = {"jpeg": b64encode(data.getvalue()).decode()}

    assert client.put(url, json=photo).status_code == 401
    assert client.get(url, headers=auth).json() == {"jpeg": None, "default_avatar": False}
    assert client.put(url, headers=auth, json=photo).status_code == 204
    assert client.put(url, headers=auth, json={"jpeg": "bm90IGEgSlBFRw=="}).status_code == 422

    reopened = _client(pack, **env)
    response = reopened.get(url, headers=auth)
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {**photo, "default_avatar": False}
    assert reopened.get(url, headers=other_auth).json() == {"jpeg": None, "default_avatar": False}
    assert reopened.delete(url).status_code == 401
    assert reopened.delete(url, headers=other_auth).status_code == 204
    assert reopened.get(url, headers=auth).json() == {**photo, "default_avatar": False}
    assert reopened.delete(url, headers=auth).status_code == 204
    assert _client(pack, **env).get(url, headers=auth).json() == {
        "jpeg": None,
        "default_avatar": True,
    }
    assert reopened.put(url, headers=auth, json=photo).status_code == 204
    assert reopened.get(url, headers=auth).json() == {**photo, "default_avatar": False}


def test_configuration_exposes_only_effective_override_origins(
    imported: Path, provider: FakeProvider
) -> None:
    response = _get(
        imported,
        provider,
        "/v1/configuration-effective",
        user=CLARA,
        uo="exemple-deutschland/bu-equipements",
    )

    assert response.status_code == 200
    parameters = {parameter["chemin"]: parameter for parameter in response.json()["parametres"]}
    amount = parameters["products.documents.max_auto_amount"]
    assert amount["valeur"] == 2000
    assert amount["origine_surcharge"] == "overlays/exemple-deutschland/_entite.yaml"
    assert parameters["security.audit"]["origine_surcharge"] is None
    endpoint = parameters["connectors.erp.endpoint"]
    assert endpoint["valeur"] == "***"
    assert "env://" not in response.text


def test_without_oidc_configuration_business_routes_are_closed(imported: Path) -> None:
    response = _client(imported).get("/v1/unites-organisationnelles")

    assert response.status_code == 503
    assert response.json() == {"detail": "authentification non configurée"}


def test_expired_demo_refuses_an_existing_signed_token(
    imported: Path, provider: FakeProvider
) -> None:
    env = oidc_env(provider) | {"INTENDANT_DEMO_EXPIRES_AT": "2000-01-01T00:00:00Z"}
    api = _client(imported, **env)
    response = api.get(
        "/v1/unites-organisationnelles",
        headers={"Authorization": f"Bearer {provider.token(BRUNO)}"},
    )
    assert response.status_code == 401
    assert api.get("/health/live").status_code == 200


def test_invalid_token_is_challenged(imported: Path, provider: FakeProvider) -> None:
    response = _client(imported, **oidc_env(provider)).get(
        "/v1/unites-organisationnelles", headers={"Authorization": "Bearer pas-un-jeton"}
    )

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_unreachable_identity_provider_answers_503(imported: Path, provider: FakeProvider) -> None:
    env = oidc_env(provider) | {"INTENDANT_OIDC_JWKS_URL": "http://127.0.0.1:9/certs"}
    headers = {"Authorization": f"Bearer {provider.token(BRUNO)}"}

    response = _client(imported, **env).get("/v1/unites-organisationnelles", headers=headers)

    assert response.status_code == 503


@pytest.mark.parametrize("uo", ["../etc", "a//b", "x" * 600])
def test_malformed_unit_is_rejected(imported: Path, provider: FakeProvider, uo: str) -> None:
    response = _get(imported, provider, "/v1/configuration-effective", uo=uo)

    assert response.status_code in (400, 422)


def test_unreadable_pack_answers_503_without_details(
    imported: Path, provider: FakeProvider
) -> None:
    (imported / "pack.yaml").write_text("schema_version: [\n", encoding="utf-8")

    response = _get(imported, provider, "/v1/configuration-effective", uo=FR_SERVICES)

    assert response.status_code == 503
    assert response.json() == {"detail": "pack illisible"}


def test_unreadable_directory_answers_503(imported: Path, provider: FakeProvider) -> None:
    (imported / ".intendant" / "annuaire.json").write_text("{", encoding="utf-8")

    response = _get(imported, provider, "/v1/unites-organisationnelles")

    assert response.status_code == 503


def test_refusal_is_not_served_when_audit_cannot_be_written(
    imported: Path, provider: FakeProvider
) -> None:
    log = imported / ".intendant" / "audit.jsonl"
    log.chmod(0o400)
    try:
        response = _get(imported, provider, "/v1/configuration-effective", uo="exemple-deutschland")
    finally:
        log.chmod(0o600)

    assert response.status_code == 503
    assert response.json() == {"detail": "journal d'audit indisponible"}


def test_unreadable_pack_makes_the_api_not_ready(pack: Path) -> None:
    (pack / "pack.yaml").unlink()

    response = _client(pack).get("/health")

    assert response.status_code == 503
    assert {"nom": "pack", "statut": "indisponible"} in response.json()["dependances"]


def test_invalid_pack_reports_forbidden_overrides(imported: Path, provider: FakeProvider) -> None:
    file = imported / "overlays" / "exemple-deutschland" / "_entite.yaml"
    text = file.read_text(encoding="utf-8").replace(
        "max_auto_amount: 2000", "max_auto_amount: 9000", 1
    )
    file.write_text(text, encoding="utf-8")

    body = _get(
        imported,
        provider,
        "/v1/configuration-effective",
        user=CLARA,
        uo="exemple-deutschland/bu-equipements",
    ).json()

    assert body["surcharges_interdites"] == 1


def test_serve_starts_uvicorn_on_the_local_host_by_default(
    pack: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr("uvicorn.run", lambda _app, **options: calls.append(options))

    result = CliRunner().invoke(
        cli, ["serve"], env={"INTENDANT_PACK_DIR": str(pack), "OTEL_SDK_DISABLED": "true"}
    )

    assert result.exit_code == 0, result.output
    assert calls[0]["host"] == "127.0.0.1"
    assert calls[0]["port"] == 8000


@pytest.mark.parametrize(
    "env",
    [
        {"INTENDANT_REDIS_URL": "http://x"},
        {"INTENDANT_OIDC_ISSUER": "http://idp.test", "INTENDANT_OIDC_JWKS_URL": "file:///etc/x"},
    ],
)
def test_serve_refuses_an_incoherent_configuration(pack: Path, env: dict[str, str]) -> None:
    result = CliRunner().invoke(
        cli,
        ["serve"],
        env={
            "INTENDANT_PACK_DIR": str(pack),
            "INTENDANT_REDIS_URL": "http://x",
            "OTEL_SDK_DISABLED": "true",
        },
    )

    assert result.exit_code == 2
    assert "Redis" in result.stderr
