import json
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from intendant.connaissances.application.results import InputError
from intendant.connaissances.infrastructure.drive_credentials import DriveCredentials
from intendant.connaissances.infrastructure.translation import GatewayTranslation
from intendant.socle.llm.public import LlmError


def test_drive_refreshes_only_the_declared_read_only_account(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected = uuid4().hex
    credentials = Mock(service_account_email="LECTURE@example.test", valid=False, token=expected)
    oauth = Mock()
    oauth.Credentials.from_service_account_file.return_value = credentials
    transport = Mock()
    modules = {
        "google.oauth2.service_account": oauth,
        "google.auth.transport.requests": transport,
    }
    monkeypatch.setattr(
        "intendant.connaissances.infrastructure.drive_credentials.import_module",
        modules.__getitem__,
    )
    adapter = DriveCredentials("compte.json", "lecture@example.test")

    assert adapter.token() == expected
    oauth.Credentials.from_service_account_file.assert_called_once_with(
        "compte.json", scopes=["https://www.googleapis.com/auth/drive.readonly"]
    )
    credentials.refresh.assert_called_once_with(transport.Request.return_value)
    with pytest.raises(InputError, match="différent"):
        DriveCredentials("compte.json", "autre@example.test").token()


@pytest.mark.parametrize(
    ("payload", "translation"),
    [
        ('{"traduction":"  Guten Tag  "}', "Guten Tag"),
        ('{"traduction":""}', None),
        ('{"traduction":42}', None),
        ("[]", None),
        ("hors format", None),
    ],
)
def test_translation_requires_a_structured_text_from_the_gateway(
    payload: str,
    translation: str | None,
) -> None:
    gateway = Mock()
    gateway.complete.return_value = SimpleNamespace(text=payload)

    assert GatewayTranslation(gateway)("fr/services", "de", "Bonjour") == translation
    [request] = gateway.complete.call_args.args
    assert request.sensitive
    assert json.loads(request.prompt.data) == {"langue": "de", "extrait": "Bonjour"}


def test_translation_failure_returns_no_answer() -> None:
    gateway = Mock()
    gateway.complete.side_effect = LlmError()
    assert GatewayTranslation(gateway)("fr/services", "de", "Bonjour") is None
