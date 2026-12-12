from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import replace

import pytest
from pytest_bdd import given, scenarios, then, when

from intendant.connaissances.application.search import KnowledgeSearch
from intendant.connaissances.domain.catalog import Document, Entry
from intendant.connaissances.domain.search import DIMENSIONS, Grant, Hit, IndexedPassage, Snapshot

pytestmark = pytest.mark.bdd
scenarios("recherche_connaissances.feature")

VECTOR = (1.0,) + (0.0,) * (DIMENSIONS - 1)
QUESTION = "Quelle est la procédure de remplacement d'un badge perdu ?"


class Monde:
    def __init__(self) -> None:
        self.admitted = {
            "fr": Entry(
                Document("fr", "fr.md", "Badge", "fr", "fr", ("fr",), "Adresse accueil France"),
                frozenset({"u-fr"}),
            ),
            "de": Entry(
                Document("de", "de.md", "Ausweis", "de", "de", ("de",), "Adresse Empfang Nord"),
                frozenset({"u-de"}),
            ),
        }
        self.live = self.admitted.copy()
        self.rows: Sequence[IndexedPassage] = ()
        self.grants: list[tuple[Grant, ...]] = []
        self.answers: list[tuple[Hit, ...]] = []
        self.service = KnowledgeSearch(self, self, self, self, self, self)

    @contextmanager
    def snapshot(self) -> Iterator[Snapshot]:
        yield Snapshot("catalogue", self.admitted)

    def current_entries(self) -> dict[str, Entry]:
        return self.live

    def replace(self, namespace: str, rows: Sequence[IndexedPassage]) -> None:
        assert namespace == "catalogue"
        self.rows = rows

    def passages(self, texts: Sequence[str]) -> tuple[tuple[float, ...], ...]:
        return (VECTOR,) * len(texts)

    def query(self, text: str) -> tuple[float, ...]:
        assert text == QUESTION
        return VECTOR

    def search(
        self,
        namespace: str,
        grants: Sequence[Grant],
        vector: tuple[float, ...],
        limit: int,
    ) -> tuple[Hit, ...]:
        assert namespace == "catalogue"
        assert vector == VECTOR
        self.grants.append(tuple(grants))
        return tuple(
            Hit(row.grant.document, row.title, row.path, row.language, row.passage, 0)
            for row in self.rows
            if row.grant in grants
        )[:limit]

    def record(self, *args: object, **kwargs: object) -> None:
        pass

    @contextmanager
    def span(self, name: str, org_unit: str) -> Iterator[None]:
        assert name.startswith("connaissances.")
        assert org_unit == ""
        yield


@given("les passages indexés des unités française et allemande", target_fixture="monde")
def initialise() -> Monde:
    monde = Monde()
    result = monde.service.index()
    assert result.documents == result.passages == 2
    return monde


@given("le droit du lecteur français est retiré dans la source courante")
def revoque(monde: Monde) -> None:
    monde.live["fr"] = replace(monde.live["fr"], readers=frozenset())


@given("le document français est modifié après indexation")
def modifie(monde: Monde) -> None:
    old = monde.live["fr"]
    monde.live["fr"] = replace(old, document=replace(old.document, text="Nouvelle consigne."))


@when("les lecteurs des deux unités posent la même question")
def deux_lecteurs(monde: Monde) -> None:
    monde.answers = [monde.service.search(user, QUESTION, 5) for user in ("u-fr", "u-de")]


@when("le lecteur français relance la recherche")
def lecteur_fr(monde: Monde) -> None:
    monde.answers = [monde.service.search("u-fr", QUESTION, 5)]


@then("chaque recherche reçoit seulement les passages autorisés")
def filtre(monde: Monde) -> None:
    assert [[grant.document for grant in query] for query in monde.grants] == [["fr"], ["de"]]
    assert [[hit.document for hit in query] for query in monde.answers] == [["fr"], ["de"]]


@then("aucun passage français ne peut être considéré")
def aucun(monde: Monde) -> None:
    assert monde.answers == [()]
    assert not monde.grants
