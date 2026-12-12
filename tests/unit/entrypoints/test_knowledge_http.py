from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header
from fastapi.testclient import TestClient

from intendant.connaissances.application.answer import KnowledgeAnswer, KnowledgeAssistant
from intendant.connaissances.domain.search import Hit, Passage
from intendant.connaissances.entrypoints.http import build_knowledge_router
from intendant.connaissances.infrastructure.feedback import SqliteFeedback
from intendant.socle.identite.public import Identity


def test_cited_answer_and_feedback_are_bound_to_authenticated_account(tmp_path: Path) -> None:
    text = "Présentez votre justificatif au bureau des badges."
    hit = Hit("badge", "Accueil", "badge.md", "fr", Passage(0, len(text), text), 0.1)
    assistant = KnowledgeAssistant(
        KnowledgeAnswer(
            lambda user, _question, _limit: (hit,) if user == "lecteur" else (),
            lambda *_args: None,
            date.today,
        ),
        lambda identity, **_: (identity, ""),
    )
    store = SqliteFeedback(tmp_path / "candidats.sqlite")
    api = FastAPI()

    def identity(subject: Annotated[str, Header()]) -> Identity:
        return Identity(subject, subject)

    api.include_router(
        build_knowledge_router(identity, lambda _user: assistant, store.save, store.rate)
    )
    with TestClient(api) as client:
        response = client.post(
            "/v1/connaissances/reponses",
            headers={"subject": "lecteur"},
            json={"question": "Où récupérer mon badge ?"},
        )
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        payload = response.json()
        assert payload["reponse"]["citations"][0]["excerpt"] == text
        feedback = {"reponse_id": payload["reponse_id"], "utile": True}
        assert (
            client.post(
                "/v1/connaissances/retours", headers={"subject": "autre"}, json=feedback
            ).status_code
            == 404
        )
        assert (
            client.post(
                "/v1/connaissances/retours", headers={"subject": "lecteur"}, json=feedback
            ).status_code
            == 204
        )
        reply = client.post(
            "/v1/connaissances/reponses",
            headers={"subject": "autre"},
            json={"question": "Où récupérer mon badge ?"},
        )
        assert not reply.json()["reponse"]["citations"]
