"""Jeton court de compte de service, limité à la lecture Drive."""

from dataclasses import dataclass
from functools import cached_property
from importlib import import_module
from typing import Any

from intendant.connaissances.application.results import InputError

_SCOPE = "https://www.googleapis.com/auth/drive.readonly"


@dataclass(frozen=True)
class DriveCredentials:
    file: str
    account: str

    @cached_property
    def _credentials(self) -> Any:
        module = import_module("google.oauth2.service_account")
        result = module.Credentials.from_service_account_file(self.file, scopes=[_SCOPE])
        if result.service_account_email.casefold() != self.account:
            raise InputError("compte de service Drive différent de celui déclaré")
        return result

    def token(self) -> str:
        try:
            credentials = self._credentials
            if not credentials.valid:
                request = import_module("google.auth.transport.requests").Request()
                credentials.refresh(request)
            token = credentials.token
            if isinstance(token, str) and token:
                return token
        except InputError:
            raise
        except Exception:
            raise InputError("identifiants de lecture Drive indisponibles") from None
        raise InputError("jeton de lecture Drive absent")
