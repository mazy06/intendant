"""Contrats du chart Helm et fumée du déploiement k3d."""

import base64
import hashlib
import json
import os
import secrets as random_secrets
import shutil
import subprocess
from html.parser import HTMLParser
from http.cookiejar import DefaultCookiePolicy
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
import yaml
from pytest_bdd import given, scenarios, then, when

pytestmark = pytest.mark.bdd
scenarios("deploiement_helm.feature")
CHART = Path(__file__).resolve().parents[3] / "deploy/helm/intendant"
SERVICES = {"api", "web", "keycloak", "postgres", "redis"}


@pytest.fixture
def helm() -> str:
    binary = shutil.which("helm")
    if binary is None:
        pytest.skip("Helm requis pour les scénarios de déploiement")
    return binary


def render(helm: str, *values: str) -> dict[str, dict[str, Any]]:
    result = subprocess.run(  # noqa: S603 (binaire local Helm, arguments contrôlés)
        [helm, "template", "intendant", str(CHART), *values],
        check=True,
        text=True,
        capture_output=True,
    )
    return {
        f"{obj['kind']}/{obj['metadata']['name']}": obj
        for obj in yaml.safe_load_all(result.stdout)
        if obj
    }


@when("le chart est rendu avec les valeurs k3d", target_fixture="objects")
def render_k3d(helm: str) -> dict[str, dict[str, Any]]:
    return render(helm, "-f", str(CHART / "values-k3d.yaml"))


@when(
    "le chart est rendu avec une origine HTTPS et un nom de secret client", target_fixture="objects"
)
def render_client(helm: str) -> dict[str, dict[str, Any]]:
    return render(
        helm, "--set", "publicOrigin=https://intendant.example.test,existingSecret=client"
    )


def deployment(objects: dict[str, dict[str, Any]], service: str) -> dict[str, Any]:
    return objects[f"Deployment/intendant-{service}"]["spec"]["template"]["spec"]


@then("le chart déclare l'API, le web, Keycloak, Postgres avec pgvector et Redis")
def components(objects: dict[str, dict[str, Any]]) -> None:
    assert {
        key.removeprefix("Service/intendant-") for key in objects if key.startswith("Service/")
    } == SERVICES
    assert "pgvector/pgvector:pg17" in deployment(objects, "postgres")["containers"][0]["image"]
    assert {key for key in objects if key.startswith("PersistentVolumeClaim/")} == {
        "PersistentVolumeClaim/intendant-api",
        "PersistentVolumeClaim/intendant-postgres",
    }


@then("chaque conteneur s'exécute sans privilège avec des ressources et des sondes")
def hardened(objects: dict[str, dict[str, Any]]) -> None:
    for service in SERVICES:
        spec = deployment(objects, service)
        assert spec["securityContext"]["runAsNonRoot"] is True
        assert spec["automountServiceAccountToken"] is False
        for container in [*spec["containers"], *spec.get("initContainers", [])]:
            security = container["securityContext"]
            assert security["readOnlyRootFilesystem"] is True
            assert security["allowPrivilegeEscalation"] is False
            assert security["capabilities"]["drop"] == ["ALL"]
            assert container["resources"]["requests"]
            assert container["resources"]["limits"]
        assert spec["containers"][0]["readinessProbe"]
        assert spec["containers"][0]["livenessProbe"]


@then("Keycloak et l'interface utilisent l'origine publique du client")
def issuer(objects: dict[str, dict[str, Any]]) -> None:
    issuer = "https://intendant.example.test/auth"
    keycloak = deployment(objects, "keycloak")["containers"][0]["env"]
    assert {"name": "KC_HOSTNAME", "value": issuer} in keycloak
    config = objects["ConfigMap/intendant-config"]["data"]
    assert issuer + "/realms/intendant" in config["intendant-config.js"]
    assert '"https://intendant.example.test/"' in config["intendant-realm.json"]
    realm = json.loads(config["intendant-realm.json"])
    [web] = realm["clients"]
    assert set(web["defaultClientScopes"]) >= {"basic", "email"}
    assert {scope["name"] for scope in realm["clientScopes"]} >= {"basic", "email"}


@then("les identifiants sont lus dans le secret Kubernetes désigné")
def secret_references(objects: dict[str, dict[str, Any]]) -> None:
    assert not any(key.startswith("Secret/") for key in objects)
    for service, key in [
        ("api", "api-db-password"),
        ("keycloak", "keycloak-db-password"),
        ("postgres", "postgres-password"),
        ("redis", "redis-password"),
    ]:
        refs = [
            entry["valueFrom"]["secretKeyRef"]
            for entry in deployment(objects, service)["containers"][0]["env"]
            if "valueFrom" in entry
        ]
        assert {"name": "client", "key": key} in refs
        assert all(ref["name"] == "client" for ref in refs)


@given("Intendant installé dans le cluster k3d de test", target_fixture="origin")
def running_cluster() -> str:
    origin = os.environ.get("INTENDANT_HELM_TEST_ORIGIN")
    if not origin:
        pytest.skip("Déploiement réel réservé au test k3d")
    return origin


@then("l'interface et l'état de santé complet répondent")
def healthy(origin: str) -> None:
    assert "<app-root" in httpx.get(origin).raise_for_status().text
    runtime = httpx.get(origin + "/intendant-config.js").raise_for_status()
    assert origin + "/auth/realms/intendant" in runtime.text
    assert httpx.get(origin + "/health/live").status_code == 200
    assert httpx.get(origin + "/health").status_code == 200


@then("l'API refuse une demande métier sans jeton")
def bearer_required(origin: str) -> None:
    assert httpx.get(origin + "/v1/unites-organisationnelles").status_code == 401


class LoginForm(HTMLParser):
    action = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "form" and attributes.get("id") == "kc-form-login":
            self.action = attributes.get("action") or ""


@then("la découverte OIDC et la demande de connexion PKCE fonctionnent sur la même origine")
def oidc(origin: str) -> None:
    issuer = origin + "/auth/realms/intendant"
    verifier = random_secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
    with httpx.Client(timeout=10) as client:
        config = client.get(issuer + "/.well-known/openid-configuration").raise_for_status().json()
        assert config["issuer"] == issuer
        token_url = config["token_endpoint"]
        assert token_url.startswith(issuer + "/")
        auth_url = config["authorization_endpoint"]
        assert auth_url.startswith(issuer + "/")
        auth = client.get(
            auth_url,
            params={
                "client_id": "intendant-web",
                "redirect_uri": origin + "/",
                "response_type": "code",
                "scope": "openid email",
                "code_challenge": challenge.decode().rstrip("="),
                "code_challenge_method": "S256",
            },
        )
        assert auth.status_code == 200
        form = LoginForm()
        form.feed(auth.text)
        assert form.action.startswith(origin + "/auth/realms/intendant/login-actions/")
        # Comme le navigateur, le test local accepte les cookies Secure sur localhost.
        if urlsplit(origin).hostname == "localhost":
            client.cookies.jar.set_policy(DefaultCookiePolicy(secure_protocols=("https", "http")))
        login_request = client.build_request(
            "POST",
            form.action,
            data={
                "username": "admin@intendant.test",
                "password": os.environ["INTENDANT_HELM_TEST_ADMIN_PASSWORD"],
            },
        )
        client.cookies.set_cookie_header(login_request)
        logged_in = client.send(login_request)
        assert logged_in.is_redirect, "La session Keycloak de démonstration n'a pas été ouverte"
        headers = _exchange_code(client, token_url, origin, verifier, logged_in)
        units = client.get(origin + "/v1/unites-organisationnelles", headers=headers)
        assert units.status_code == 200
        assert {"exemple-france/bu-services", "exemple-deutschland/bu-equipements"}.issubset(
            units.json()["unites"]
        )
        if os.environ.get("INTENDANT_HELM_TEST_PROFILE") == "bedrock":
            _assert_cloud_models(client, origin, headers)


def _exchange_code(
    client: httpx.Client, token_url: str, origin: str, verifier: str, logged_in: httpx.Response
) -> dict[str, str]:
    callback = urlsplit(logged_in.headers["location"])
    assert f"{callback.scheme}://{callback.netloc}{callback.path}" == origin + "/"
    code = parse_qs(callback.query)["code"][0]
    token = client.post(
        token_url,
        data={
            "grant_type": "authorization_code",
            "client_id": "intendant-web",
            "redirect_uri": origin + "/",
            "code": code,
            "code_verifier": verifier,
        },
    )
    assert token.status_code == 200
    return {"Authorization": "Bearer " + token.json()["access_token"]}


def _assert_cloud_models(client: httpx.Client, origin: str, headers: dict[str, str]) -> None:
    for uo, model in {
        "exemple-france/bu-services": "bedrock-nova-lite",
        "exemple-deutschland/bu-equipements": "bedrock-nova-micro",
    }.items():
        config = (
            client.get(origin + "/v1/configuration-effective", params={"uo": uo}, headers=headers)
            .raise_for_status()
            .json()
        )
        assert any(
            field["chemin"] == "llm.default" and field["valeur"] == model
            for field in config["parametres"]
        )
