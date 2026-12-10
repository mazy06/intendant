"""Racine de composition : câble les adaptateurs du contexte organisation."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from morphic.organisation.infrastructure.directory import JsonDirectoryRepository, ScimExportReader
from morphic.organisation.infrastructure.json_schema import JsonSchemaPackChecker
from morphic.organisation.infrastructure.secrets import (
    EnvSecretResolver,
    SchemeSecretResolver,
    UnconfiguredSecretResolver,
    VaultSecretResolver,
)
from morphic.organisation.infrastructure.yaml_pack import YamlMergePolicyProvider, YamlPackSource
from morphic.organisation.public import (
    DirectoryQueries,
    DirectorySource,
    ImportDirectory,
    PackServices,
    ResolveEffectiveConfiguration,
    ResolveRuntimeConfiguration,
    ValidatePack,
)

_PRODUCT_DATA = Path(__file__).resolve().parents[1] / "organisation" / "infrastructure" / "data"
# Instantané de l'annuaire : à côté du pack, dans un dossier que son .gitignore exclut de Git.
DIRECTORY_SNAPSHOT = Path(".morphic") / "annuaire.json"


def build_pack_services(pack_dir: Path, environ: Mapping[str, str] | None = None) -> PackServices:
    """`environ` : variables d'environnement (secrets `env://`, configuration de Vault)."""
    env = os.environ if environ is None else environ
    pack = YamlPackSource(pack_dir, _PRODUCT_DATA / "defaults.yaml")
    policies = YamlMergePolicyProvider(_PRODUCT_DATA / "merge_policy.yaml")
    directory = JsonDirectoryRepository(pack_dir / DIRECTORY_SNAPSHOT)
    resolve = ResolveEffectiveConfiguration(pack, policies, directory)
    schema = JsonSchemaPackChecker(_PRODUCT_DATA / "schemas")
    return PackServices(
        resolve=resolve,
        validate=ValidatePack(pack, policies, schema, directory),
        runtime=ResolveRuntimeConfiguration(resolve, _secret_resolver(env)),
        import_directory=ImportDirectory(pack, directory),
        directory=DirectoryQueries(directory),
    )


def build_scim_source(export_dir: Path) -> DirectorySource:
    """Export SCIM 2.0 : dossier contenant `Users.json` et `Groups.json`."""
    return ScimExportReader(export_dir)


def _secret_resolver(env: Mapping[str, str]) -> SchemeSecretResolver:
    address, token = env.get("VAULT_ADDR", ""), env.get("VAULT_TOKEN", "")
    vault = (
        VaultSecretResolver(address, token)
        if address and token
        else UnconfiguredSecretResolver("Vault non configuré (VAULT_ADDR et VAULT_TOKEN absents)")
    )
    return SchemeSecretResolver(env=EnvSecretResolver(env), vault=vault)
