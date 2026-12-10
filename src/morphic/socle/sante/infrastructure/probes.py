"""Sondes des dépendances : Postgres, Redis, service HTTP.

Chaque sonde répond en temps borné (`timeout`, 2 s par défaut) et ne lève jamais. Aucune
adresse ni message d'erreur ne sort d'une sonde : l'état suffit, le détail reste au serveur.
"""

from __future__ import annotations

import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlsplit

import psycopg

DEFAULT_TIMEOUT = 2.0
_PONG = b"+PONG"


class InvalidProbeAddressError(ValueError):
    """Adresse de dépendance mal formée : refusée à la construction, pas à chaque sonde."""


@dataclass(frozen=True, slots=True)
class PostgresProbe:
    url: str
    timeout: float = DEFAULT_TIMEOUT
    name: str = "postgres"

    def check(self) -> bool:
        try:
            with psycopg.Connection.connect(
                self.url, connect_timeout=max(1, round(self.timeout))
            ) as connection:
                connection.execute("SELECT 1")
        except psycopg.Error:
            return False
        return True


@dataclass(frozen=True, slots=True)
class RedisProbe:
    """`PING` en protocole texte de Redis, sans client : `redis://hôte[:port]`."""

    host: str
    port: int
    timeout: float = DEFAULT_TIMEOUT
    name: str = "redis"

    @classmethod
    def from_url(cls, url: str, timeout: float = DEFAULT_TIMEOUT) -> RedisProbe:
        parts = urlsplit(url)
        try:
            port = parts.port or 6379
        except ValueError:
            raise InvalidProbeAddressError("adresse Redis : port invalide") from None
        if parts.scheme != "redis" or not parts.hostname:
            raise InvalidProbeAddressError("adresse Redis attendue : redis://hôte[:port]")
        return cls(parts.hostname, port, timeout)

    def check(self) -> bool:
        try:
            with socket.create_connection((self.host, self.port), timeout=self.timeout) as sock:
                sock.sendall(b"PING\r\n")
                return sock.recv(64).startswith(_PONG)
        except OSError:
            return False


@dataclass(frozen=True, slots=True)
class HttpProbe:
    """Réponse 2xx attendue sur `url` (http ou https), sans suivre d'autre schéma."""

    name: str
    url: str
    timeout: float = DEFAULT_TIMEOUT

    def __post_init__(self) -> None:
        parts = urlsplit(self.url)
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            raise InvalidProbeAddressError(f"adresse {self.name} attendue : http(s)://hôte/…")

    def check(self) -> bool:
        try:
            # Schéma vérifié à la construction : http ou https uniquement.
            with urllib.request.urlopen(self.url, timeout=self.timeout) as response:  # noqa: S310
                code: int = response.status
        except (OSError, urllib.error.URLError, ValueError):
            return False
        return 200 <= code < 300  # noqa: PLR2004 (plage HTTP de succès)
