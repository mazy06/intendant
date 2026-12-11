"""Adaptateurs `DocumentStore` : stockage objet S3 (MinIO) et disque local.

La clé est `<UO>/<empreinte>` : un document n'est lisible que sous le préfixe de son UO.
"""

from __future__ import annotations

import io
import os
from pathlib import Path

from minio import Minio
from minio.error import S3Error
from urllib3.exceptions import HTTPError


class FileSystemDocumentStore:
    """Pour la CLI sans Docker : `<racine>/<UO>/<empreinte>`, droits 0600."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def put(self, key: str, content: bytes, mime: str) -> None:  # noqa: ARG002 (port)
        path = self._root / key
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "wb") as file:
            file.write(content)

    def get(self, key: str) -> bytes:
        try:
            descriptor = os.open(self._root / key, os.O_RDONLY | os.O_NOFOLLOW)
        except FileNotFoundError as error:
            raise KeyError(key) from error
        with os.fdopen(descriptor, "rb") as file:
            return file.read()


class S3DocumentStore:
    def __init__(self, client: Minio, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    def put(self, key: str, content: bytes, mime: str) -> None:
        try:
            self._client.put_object(
                self._bucket, key, io.BytesIO(content), len(content), content_type=mime
            )
        except S3Error as error:
            raise OSError(f"stockage S3 : {error.code}") from error
        except HTTPError:
            raise OSError("stockage S3 injoignable") from None

    def get(self, key: str) -> bytes:
        try:
            response = self._client.get_object(self._bucket, key)
        except S3Error as error:
            if error.code == "NoSuchKey":
                raise KeyError(key) from error
            raise OSError(f"stockage S3 : {error.code}") from error
        except HTTPError:
            raise OSError("stockage S3 injoignable") from None
        try:
            return bytes(response.read())
        finally:
            response.close()
            response.release_conn()
