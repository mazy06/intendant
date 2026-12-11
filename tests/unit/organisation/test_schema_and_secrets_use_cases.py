"""Cas d'usage de S2 : validation par le schéma, références et résolution des secrets."""

from __future__ import annotations

import re

import pytest

from intendant.organisation.application.configuration import (
    ResolveEffectiveConfiguration,
    ResolveRuntimeConfiguration,
    ValidatePack,
)
from intendant.organisation.application.errors import InvalidPackError, MissingSecretsError
from intendant.organisation.domain.configuration import ConfigViolation
from intendant.organisation.domain.org_unit import OrgUnitPath
from intendant.organisation.domain.secrets import SecretValue
from tests.builders.configuration import policy
from tests.fakes.audit import RecordingAuditTrail
from tests.fakes.pack import (
    FixedMergePolicyProvider,
    FixedPackSchema,
    InMemoryPackSource,
    InMemorySecretResolver,
)

pytestmark = pytest.mark.unit

POLICY = FixedMergePolicyProvider(policy(**{"budgets.llm_monthly_eur": "budget"}))
FR = "exemple-france"
BU = "exemple-france/bu-services"
ENDPOINT = "connectors.erp.endpoint"


def _pack(
    entity: dict[str, object] | None = None, group: dict[str, object] | None = None
) -> InMemoryPackSource:
    entity = (
        {"connectors": {"erp": {"type": "odoo", "endpoint": "env://ODOO_FR_URL"}}}
        if entity is None
        else entity
    )
    return InMemoryPackSource(
        {}, group or {"budgets": {"llm_monthly_eur": 100}}, {FR: entity, BU: {}}
    )


def _runtime(pack: InMemoryPackSource, secrets: dict[str, str]) -> ResolveRuntimeConfiguration:
    return ResolveRuntimeConfiguration(
        ResolveEffectiveConfiguration(pack, POLICY),
        InMemorySecretResolver(secrets),
        RecordingAuditTrail(),
    )


# Validation


def test_validate_reports_schema_violations_and_receives_every_file() -> None:
    schema_error = ConfigViolation("overlays/exemple-france/_entite.yaml", "x", "paramètre inconnu")
    schema = FixedPackSchema(schema_error)
    pack = _pack()

    assert ValidatePack(pack, POLICY, schema).execute() == (schema_error,)
    assert [f.source for f in schema.received] == [f.source for f in pack.files()]


def test_schema_violations_take_precedence_over_merge_checks() -> None:
    """Un pack mal typé n'est pas fusionné : on évite des erreurs en double et trompeuses."""
    schema_error = ConfigViolation(
        "overlays/exemple-france/_entite.yaml", "budgets.llm_monthly_eur", "type invalide"
    )
    pack = _pack({"budgets": {"llm_monthly_eur": "beaucoup"}})

    assert ValidatePack(pack, POLICY, FixedPackSchema(schema_error)).execute() == (schema_error,)


def test_malformed_secret_reference_is_a_violation_of_the_file_that_declares_it() -> None:
    pack = _pack({"connectors": {"erp": {"type": "odoo", "endpoint": "vault://secret/odoo"}}})

    violations = ValidatePack(pack, POLICY, FixedPackSchema()).execute()

    assert [(v.source, v.path) for v in violations] == [
        ("overlays/exemple-france/_entite.yaml", ENDPOINT)
    ]
    assert "vault://<montage>/<chemin>#<clé>" in violations[0].reason


def test_malformed_reference_in_the_group_is_reported_under_defaults() -> None:
    pack = _pack(
        entity={}, group={"connectors": {"erp": {"type": "odoo", "endpoint": "env://odoo url"}}}
    )

    violations = ValidatePack(pack, POLICY, FixedPackSchema()).execute()

    assert [(v.source, v.path) for v in violations] == [("pack.yaml", f"defaults.{ENDPOINT}")]


def test_validate_does_not_need_secret_values() -> None:
    assert ValidatePack(_pack(), POLICY, FixedPackSchema()).execute() == ()


# Résolution à l'exécution


def test_runtime_configuration_masks_resolved_secrets() -> None:
    runtime = _runtime(_pack(), {"env://ODOO_FR_URL": "https://odoo.exemple.fr"}).execute(
        OrgUnitPath(BU)
    )

    assert runtime.value(ENDPOINT) == SecretValue("https://odoo.exemple.fr")
    assert str(runtime.value(ENDPOINT)) == "***"
    assert runtime.reveal(ENDPOINT) == "https://odoo.exemple.fr"
    assert runtime.value("connectors.erp.type") == "odoo"
    assert runtime.origin(ENDPOINT) == "overlays/exemple-france/_entite.yaml"
    assert runtime.secret_paths() == (ENDPOINT,)


def test_reveal_refuses_a_parameter_that_is_not_a_secret() -> None:
    runtime = _runtime(_pack(), {"env://ODOO_FR_URL": "u"}).execute(OrgUnitPath(BU))

    with pytest.raises(KeyError, match=re.escape("connectors.erp.type")):
        runtime.reveal("connectors.erp.type")


def test_every_missing_secret_is_listed_by_reference_only() -> None:
    entity = {
        "connectors": {"erp": {"type": "odoo", "endpoint": "env://ODOO_FR_URL"}},
        "llm": {"default": "vault://secret/llm#modele"},
    }

    with pytest.raises(MissingSecretsError) as raised:
        _runtime(_pack(entity), {}).execute(OrgUnitPath(BU))

    assert raised.value.references == ["env://ODOO_FR_URL", "vault://secret/llm#modele"]


def test_runtime_resolves_only_the_secrets_of_its_scope() -> None:
    entity = {
        "connectors": {"erp": {"type": "odoo", "endpoint": "env://ODOO_FR_URL"}},
        "llm": {"default": "env://LLM_MODELE"},
    }

    runtime = _runtime(_pack(entity), {"env://LLM_MODELE": "m"}).execute(OrgUnitPath(BU), "llm")

    assert runtime.secret_paths() == ("llm.default",)
    assert runtime.value(ENDPOINT) == "env://ODOO_FR_URL"  # hors du périmètre : non résolu


def test_runtime_refuses_an_invalid_pack() -> None:
    pack = _pack({"budgets": {"llm_monthly_eur": 500}})

    with pytest.raises(InvalidPackError, match="1 surcharge"):
        _runtime(pack, {}).execute(OrgUnitPath(BU))


def test_runtime_refuses_a_malformed_reference() -> None:
    pack = _pack({"connectors": {"erp": {"type": "odoo", "endpoint": "env://odoo url"}}})

    with pytest.raises(InvalidPackError, match=re.escape(ENDPOINT)):
        _runtime(pack, {}).execute(OrgUnitPath(BU))
