"""Références de secrets et valeurs masquées (domaine)."""

from __future__ import annotations

import pytest

from intendant.organisation.domain.secrets import (
    InvalidSecretReferenceError,
    SecretReference,
    SecretValue,
    find_secret_references,
    parse_secret_reference,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("env://ODOO_FR_URL", SecretReference("env", "ODOO_FR_URL")),
        ("env://_X1", SecretReference("env", "_X1")),
        (
            "vault://secret/intendant/fr#odoo_url",
            SecretReference("vault", "secret/intendant/fr#odoo_url"),
        ),
    ],
)
def test_well_formed_references_are_parsed(text: str, expected: SecretReference) -> None:
    assert parse_secret_reference(text) == expected


@pytest.mark.parametrize("text", ["https://odoo.exemple.fr", "fr", "", "ENV://X", "envX"])
def test_ordinary_text_is_not_a_reference(text: str) -> None:
    assert parse_secret_reference(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "env://",
        "env://odoo url",
        "env://1ABC",
        "env://odoo-url",
        "vault://",
        "vault://secret/odoo",
        "vault://secret#",
        "vault://#cle",
        "vault://secret/../odoo#cle",
        "vault://secret//odoo#cle",
    ],
)
def test_malformed_references_are_rejected(text: str) -> None:
    with pytest.raises(InvalidSecretReferenceError):
        parse_secret_reference(text)


def test_reference_text_round_trips() -> None:
    assert str(SecretReference("vault", "secret/a#b")) == "vault://secret/a#b"


def test_vault_reference_splits_mount_path_and_key() -> None:
    reference = SecretReference("vault", "secret/intendant/fr#odoo_url")

    assert reference.vault_parts() == ("secret", "intendant/fr", "odoo_url")


def test_vault_parts_are_refused_for_an_environment_reference() -> None:
    with pytest.raises(ValueError, match="vault"):
        SecretReference("env", "X").vault_parts()


def test_secret_value_never_shows_its_content() -> None:
    secret = SecretValue("p@ssw0rd")

    assert str(secret) == "***"
    assert repr(secret) == "***"
    assert f"{secret}" == "***"
    assert "p@ssw0rd" not in repr([secret, {"k": secret}])
    assert secret.reveal() == "p@ssw0rd"


def test_secret_values_compare_by_content_without_revealing_it() -> None:
    distinct = {SecretValue("a"), SecretValue("a"), SecretValue("b")}

    assert len(distinct) == 2


def test_references_are_found_in_flat_values() -> None:
    values = {
        "connectors.erp.endpoint": "env://ODOO_FR_URL",
        "locale.language": "fr",
        "security.pii_masking": ["iban", "env://NOT_A_REF_IN_LIST"],
        "budgets.llm_monthly_eur": 200,
    }

    assert find_secret_references(values) == {
        "connectors.erp.endpoint": SecretReference("env", "ODOO_FR_URL")
    }
