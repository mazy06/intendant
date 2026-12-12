"""Accès web à l'assistant avec l'identité OIDC du compte courant."""

from collections.abc import Callable
from typing import Annotated, Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from intendant.connaissances.application.answer import Answer, KnowledgeAssistant
from intendant.connaissances.application.results import CatalogError, InputError
from intendant.connaissances.domain.search import MAX_CHARS
from intendant.organisation.public import AuditUnavailableError
from intendant.socle.identite.public import Identity


class KnowledgeQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_CHARS, pattern=r"\S")
    langue: Literal["fr", "de"] = "fr"


class KnowledgeFeedback(BaseModel):
    reponse_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    utile: bool


class KnowledgeReply(BaseModel):
    reponse_id: str
    reponse: Answer


class Rate(Protocol):
    def __call__(self, actor: str, identifier: str, *, useful: bool) -> bool: ...


def build_knowledge_router(
    identity: Callable[..., Identity],
    assistant: Callable[[Identity], KnowledgeAssistant],
    save: Callable[[str, str, Answer], str],
    rate: Rate,
) -> APIRouter:
    router = APIRouter(prefix="/v1/connaissances", tags=["connaissances"])

    @router.post("/reponses", operation_id="repondreConnaissances")
    def answer(
        user: Annotated[Identity, Depends(identity)],
        body: KnowledgeQuestion,
        response: Response,
    ) -> KnowledgeReply:
        response.headers["Cache-Control"] = "no-store"
        try:
            result = assistant(user).ask(user.user_name, body.question, body.langue)
            return KnowledgeReply(
                reponse_id=save(user.actor, body.question, result), reponse=result
            )
        except (CatalogError, InputError, AuditUnavailableError):
            raise HTTPException(
                503, "Assistant de connaissances indisponible pour ce compte."
            ) from None

    @router.post("/retours", status_code=204, operation_id="noterReponseConnaissances")
    def feedback(
        user: Annotated[Identity, Depends(identity)],
        body: KnowledgeFeedback,
    ) -> Response:
        try:
            saved = rate(user.actor, body.reponse_id, useful=body.utile)
        except CatalogError:
            raise HTTPException(503, "Retour temporairement indisponible.") from None
        if not saved:
            raise HTTPException(404, "Réponse indisponible.")
        return Response(status_code=204)

    return router
