"""Racine de composition : câble les adaptateurs du contexte organisation."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from morphic.organisation.infrastructure.json_schema import JsonSchemaPackChecker
from morphic.organisation.infrastructure.secrets import (
    EnvSecretResolver,
    SchemeSecretResolver,
    UnconfiguredSecretResolver,
    VaultSecretResolver,
)
from morphic.organisation.infrastructure.yaml_pack import YamlMergePolicyProvider, YamlPackSource
from morphic.organisation.public import (
    PackServices,
    ResolveEffectiveConfiguration,
    ResolveRuntimeConfiguration,
    ValidatePack,
)

_PRODUCT_DATA = Path(__file__).resolve().parents[1] / "organisation" / "infrastructure" / "data"


def build_pack_services(pack_dir: Path, environ: Mapping[str, str] | None = None) -> PackServices:
    """`environ` : variables d'environnement (secrets `env://`, configuration de Vault)."""
    env = os.environ if environ is None else environ
    pack = YamlPackSource(pack_dir, _PRODUCT_DATA / "defaults.yaml")
    policies = YamlMergePolicyProvider(_PRODUCT_DATA / "merge_policy.yaml")
    resolve = ResolveEffectiveConfiguration(pack, policies)
    return PackServices(
        resolve=resolve,
        validate=ValidatePack(pack, policies, JsonSchemaPackChecker(_PRODUCT_DATA / "schemas")),
        runtime=ResolveRuntimeConfiguration(resolve, _secret_resolver(env)),
    )


def _secret_resolver(env: Mapping[str, str]) -> SchemeSecretResolver:
    address, token = env.get("VAULT_ADDR", ""), env.get("VAULT_TOKEN", "")
    vault = (
        VaultSecretResolver(address, token)
        if address and token
        else UnconfiguredSecretResolver("Vault non configuré (VAULT_ADDR et VAULT_TOKEN absents)")
    )
    return SchemeSecretResolver(env=EnvSecretResolver(env), vault=vault)
