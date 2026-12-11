"""Profil du compte authentifié. Le sujet provient exclusivement du jeton vérifié."""

from base64 import b64decode, b64encode
from binascii import Error
from collections.abc import Callable
from io import BytesIO
from typing import Annotated, Self

from fastapi import APIRouter, Depends, HTTPException, Response, status
from PIL import Image
from pydantic import BaseModel, Field, StringConstraints, model_validator

from intendant.socle.identite.public import Identity

_MAX_PHOTO = 192 * 1024
_MAX_DIMENSION = 256


class ProfilePhoto(BaseModel):
    jpeg: str | None
    default_avatar: bool


class ProfilePhotoUpdate(BaseModel):
    jpeg: str = Field(max_length=(_MAX_PHOTO * 4) // 3)


class ProfileName(BaseModel):
    given_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]
    family_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]

    @model_validator(mode="after")
    def require_name(self) -> Self:
        if not (self.given_name or self.family_name):
            raise ValueError("Renseignez le prénom ou le nom.")
        return self


def build_profile_router(
    identity: Callable[..., Identity],
    read_photo: Callable[[str], bytes | None],
    write_photo: Callable[[str, bytes], None],
) -> APIRouter:
    router = APIRouter(prefix="/v1/profil", tags=["profil"])

    @router.get("/photo", operation_id="lirePhotoProfil")
    def read(user: Annotated[Identity, Depends(identity)], response: Response) -> ProfilePhoto:
        try:
            photo = read_photo(user.subject)
        except OSError:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE) from None
        response.headers["Cache-Control"] = "no-store"
        return ProfilePhoto(
            jpeg=b64encode(photo).decode("ascii") if photo else None,
            default_avatar=photo == b"",
        )

    @router.put("/photo", operation_id="modifierPhotoProfil", status_code=204)
    def write(user: Annotated[Identity, Depends(identity)], update: ProfilePhotoUpdate) -> None:
        try:
            photo = b64decode(update.jpeg, validate=True)
            with Image.open(BytesIO(photo), formats=["JPEG"]) as image:
                if max(image.size) > _MAX_DIMENSION:
                    raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "256 pixels maximum")
                image.load()
        except (Error, ValueError, OSError, Image.DecompressionBombError):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "JPEG invalide") from None
        try:
            write_photo(user.subject, photo)
        except OSError:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE) from None

    @router.delete("/photo", operation_id="retirerPhotoProfil", status_code=204)
    def remove(user: Annotated[Identity, Depends(identity)]) -> None:
        # Le fichier vide mémorise le choix de l'avatar standard, même avec une photo OIDC.
        try:
            write_photo(user.subject, b"")
        except OSError:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE) from None

    return router


def build_profile_name_router(
    identity: Callable[..., Identity],
    read_name: Callable[[str], bytes | None],
    write_name: Callable[[str, bytes], None],
) -> APIRouter:
    router = APIRouter(prefix="/v1/profil", tags=["profil"])

    @router.get("/nom", operation_id="lireNomProfil")
    def read(
        user: Annotated[Identity, Depends(identity)], response: Response
    ) -> ProfileName | None:
        try:
            data = read_name(user.subject)
            name = ProfileName.model_validate_json(data) if data is not None else None
        except (OSError, ValueError):
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE) from None
        response.headers["Cache-Control"] = "no-store"
        return name

    @router.put("/nom", operation_id="modifierNomProfil")
    def write(
        user: Annotated[Identity, Depends(identity)], update: ProfileName, response: Response
    ) -> ProfileName:
        try:
            write_name(user.subject, update.model_dump_json().encode())
        except OSError:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE) from None
        response.headers["Cache-Control"] = "no-store"
        return update

    return router
