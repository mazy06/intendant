"""Exécuteur LangGraph et persistance des traitements : SQLite toujours, Postgres si
`INTENDANT_TEST_DATABASE_URL` est défini (service Postgres de la CI)."""

from __future__ import annotations

import os
import sqlite3
import stat
import uuid
from collections.abc import Callable, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from threading import Barrier
from typing import Any

import psycopg
import pytest

from intendant.socle.audit.public import AuditEvent, AuditRecorder
from intendant.socle.orchestration.application.errors import PolicyUnavailableError
from intendant.socle.orchestration.application.use_cases import StartWorkflow, StepJournal
from intendant.socle.orchestration.domain.run import (
    Decision,
    DecisionRefusedError,
    InvalidRunRequestError,
    RunRequest,
    RunStatus,
    UnknownRunError,
)
from intendant.socle.orchestration.infrastructure.approbation_graph import (
    WORKFLOW,
    approbation_definition,
)
from intendant.socle.orchestration.infrastructure.checkpointers import (
    CheckpointStore,
    CheckpointStoreError,
    postgres_store,
    sqlite_store,
)
from intendant.socle.orchestration.infrastructure.runner import LangGraphRunner, UuidRunIds
from intendant.socle.orchestration.infrastructure.waiting_graph import (
    ProductStep,
    StepResult,
    waiting_definition,
)
from tests.fakes.audit import InMemoryAuditLog
from tests.fakes.llm import RecordingLlmTracer

pytestmark = pytest.mark.contract

DATABASE_URL = os.environ.get("INTENDANT_TEST_DATABASE_URL")
WAITING = "en_attente_de_suite"
CEILINGS = {"fr": Decimal(5000), "de": Decimal(2000), "de/equipements": Decimal(2000)}


class _Policies:
    def ceiling_for(self, org_unit: str) -> Decimal:
        try:
            return CEILINGS[org_unit]
        except KeyError:
            raise PolicyUnavailableError(f"UO inconnue : {org_unit}") from None


class _Clock:
    def now(self) -> datetime:
        return datetime(2026, 12, 10, tzinfo=UTC)


ROUTED = "attente_aiguillee"


def _route(org_unit: str, inputs: Mapping[str, str], previous: Mapping[str, Any]) -> StepResult:
    assert previous == {}
    """Étape produit de test : la clé dit où aller ; `boom` fait échouer l'étape."""
    key = inputs["cle"]
    if key.endswith("boom"):
        raise RuntimeError("lecture impossible")
    if key.endswith("ok"):
        return StepResult("lue", "attente_controles", {"uo": org_unit, "montant": "12.50"})
    if key.endswith("non"):
        return StepResult("refuse", None)
    return StepResult("non_lue", "attente")


class Harness:
    """Un « processus » : sa propre connexion à la base et son propre exécuteur."""

    def __init__(self, open_store: Callable[[], CheckpointStore], log: InMemoryAuditLog) -> None:
        self._open = open_store
        self.log = log
        self.tracer = RecordingLlmTracer()
        self.store = open_store()
        journal = StepJournal(AuditRecorder(log, _Clock(), "local:a", "socle"), self.tracer)
        self.runner = LangGraphRunner(
            {
                WORKFLOW: approbation_definition(_Policies()),
                WAITING: waiting_definition(
                    WAITING, "enregistrement", "attente", ["cle"], ["expediteur"]
                ),
                ROUTED: waiting_definition(
                    ROUTED,
                    "enregistrement",
                    "attente",
                    ["cle"],
                    step=ProductStep("lecture", _route, ("attente_controles",)),
                ),
            },
            journal,
            self.store.saver,
        )

    def restart(self) -> Harness:
        self.store.close()
        return Harness(self._open, self.log)

    def steps(self, run_id: str) -> list[tuple[str, str]]:
        return [
            (e.resource.split("/", 1)[1], e.outcome)
            for e in self.log.events
            if isinstance(e, AuditEvent) and e.resource.startswith(f"{run_id}/")
        ]


@pytest.fixture(params=["sqlite", "postgres"])
def harness(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[Harness]:
    if request.param == "postgres":
        if not DATABASE_URL:
            pytest.skip("INTENDANT_TEST_DATABASE_URL absent : Postgres testé en CI")
        url = DATABASE_URL

        def open_store() -> CheckpointStore:
            return postgres_store(url)
    else:

        def open_store() -> CheckpointStore:
            return sqlite_store(tmp_path / ".intendant" / "traitements.sqlite")

    world = Harness(open_store, InMemoryAuditLog())
    yield world
    world.store.close()


def _start(h: Harness, org_unit: str, amount: str) -> str:
    run_id = UuidRunIds().new(WORKFLOW)
    h.runner.start(run_id, RunRequest(WORKFLOW, org_unit, {"reference": "R-42", "montant": amount}))
    return run_id


def test_legacy_wait_can_resume_after_versioned_review_upgrade(harness: Harness) -> None:
    run_id = UuidRunIds().new(ROUTED)
    state = harness.runner.start(run_id, RunRequest(ROUTED, "fr", {"cle": "ok"}))
    assert state.step == "attente_controles"
    upgraded = LangGraphRunner(
        {
            ROUTED: waiting_definition(
                ROUTED,
                "enregistrement",
                "attente",
                ["cle"],
                step=ProductStep("lecture", _route, ("attente_controles",)),
                review_waits=("attente_controles",),
            ),
        },
        StepJournal(AuditRecorder(harness.log, _Clock(), "local:a", "socle"), harness.tracer),
        harness.store.saver,
    )
    assert upgraded.resume(run_id, Decision.APPROUVE).outcome == "approuve"


def test_concurrent_idempotent_starts_publish_one_run(harness: Harness) -> None:
    key = uuid.uuid4().hex
    barrier = Barrier(2, timeout=10)

    def start() -> str:
        worker = Harness(harness._open, harness.log)
        try:
            audit = AuditRecorder(worker.log, _Clock(), "local:a", "socle")
            service = StartWorkflow(
                worker.runner, UuidRunIds(), audit, worker.tracer, lock=worker.store.lock
            )
            barrier.wait()
            return service.execute(
                RunRequest(WAITING, "fr", {"cle": "fr/pdf"}), dedupe_key=key
            ).run_id
        finally:
            worker.store.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        one = pool.submit(start)
        two = pool.submit(start)
        run_id = one.result(timeout=15)
        assert two.result(timeout=15) == run_id
    assert harness.runner.state(run_id).status is RunStatus.EN_ATTENTE
    assert harness.steps(run_id) == [("enregistrement", "termine")]


def test_amount_under_the_ceiling_finishes_without_pause(harness: Harness) -> None:
    run_id = _start(harness, "fr", "3000")

    state = harness.runner.state(run_id)
    assert (state.status, state.outcome, state.step) == (RunStatus.TERMINE, "approuve_auto", None)
    assert harness.steps(run_id) == [("controle_plafond", "termine"), ("enregistrement", "termine")]


def test_amount_over_the_ceiling_pauses_on_the_human_step(harness: Harness) -> None:
    run_id = _start(harness, "de/equipements", "3000")

    state = harness.runner.state(run_id)
    assert (state.status, state.step, state.org_unit) == (
        RunStatus.EN_ATTENTE,
        "validation_humaine",
        "de/equipements",
    )
    assert harness.steps(run_id) == [("controle_plafond", "termine")]


def test_pause_survives_a_restart_and_resumes_with_the_decision(harness: Harness) -> None:
    run_id = _start(harness, "de/equipements", "3000")

    restarted = harness.restart()
    state = restarted.runner.resume(run_id, Decision.APPROUVE)

    assert (state.status, state.outcome) == (RunStatus.TERMINE, "approuve")
    assert restarted.steps(run_id) == [
        ("controle_plafond", "termine"),
        ("validation_humaine", "approuve"),
        ("enregistrement", "termine"),
    ]
    harness.store = restarted.store


def test_rejection_ends_without_recording(harness: Harness) -> None:
    run_id = _start(harness, "de", "3000")

    state = harness.runner.resume(run_id, Decision.REJETE)

    assert (state.status, state.outcome) == (RunStatus.TERMINE, "rejete")
    assert ("enregistrement", "termine") not in harness.steps(run_id)


def test_finished_run_cannot_be_resumed(harness: Harness) -> None:
    run_id = _start(harness, "fr", "10")

    with pytest.raises(DecisionRefusedError):
        harness.runner.resume(run_id, Decision.APPROUVE)


def test_unknown_run_is_reported(harness: Harness) -> None:
    with pytest.raises(UnknownRunError):
        harness.runner.state(f"{WORKFLOW}-{uuid.uuid4().hex}")


def test_invalid_inputs_and_unknown_workflow_start_nothing(harness: Harness) -> None:
    run_id = UuidRunIds().new(WORKFLOW)
    with pytest.raises(InvalidRunRequestError, match="montant"):
        harness.runner.start(run_id, RunRequest(WORKFLOW, "fr", {"reference": "R-1"}))
    with pytest.raises(InvalidRunRequestError, match="inconnu"):
        harness.runner.start(run_id, RunRequest("autre", "fr", {}))

    with pytest.raises(UnknownRunError):
        harness.runner.state(run_id)


def test_failing_step_leaves_the_run_in_failure(harness: Harness) -> None:
    run_id = UuidRunIds().new(WORKFLOW)

    with pytest.raises(PolicyUnavailableError):
        harness.runner.start(
            run_id, RunRequest(WORKFLOW, "it", {"reference": "R-1", "montant": "1"})
        )

    state = harness.runner.state(run_id)
    assert (state.status, state.step) == (RunStatus.ECHEC, "controle_plafond")
    with pytest.raises(DecisionRefusedError):
        harness.runner.resume(run_id, Decision.APPROUVE)


def test_each_step_is_traced_with_the_unit(harness: Harness) -> None:
    run_id = _start(harness, "de", "3000")
    harness.runner.resume(run_id, Decision.APPROUVE)

    assert [(s[0], s[1], s[3]["intendant.step"]) for s in harness.tracer.spans] == [
        ("workflow.step", "de", "controle_plafond"),
        ("workflow.step", "de", "validation_humaine"),
        ("workflow.step", "de", "enregistrement"),
    ]


def test_sqlite_store_is_private_and_excluded_from_git(tmp_path: Path) -> None:
    path = tmp_path / ".intendant" / "traitements.sqlite"
    sqlite_store(path).close()

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert (path.parent / ".gitignore").read_text(encoding="utf-8") == "*\n"


def test_sqlite_store_refuses_a_symlink(tmp_path: Path) -> None:
    folder = tmp_path / ".intendant"
    folder.mkdir()
    target = tmp_path / "ailleurs.sqlite"
    sqlite3.connect(target).close()
    (folder / "traitements.sqlite").symlink_to(target)

    with pytest.raises(CheckpointStoreError, match="inutilisable"):
        sqlite_store(folder / "traitements.sqlite")


def test_unreachable_postgres_does_not_leak_the_url() -> None:
    url = "postgresql://intendant:mot-de-passe-secret@127.0.0.1:9/intendant"

    with pytest.raises(CheckpointStoreError) as error:
        postgres_store(url)

    assert "mot-de-passe" not in str(error.value)
    assert error.value.__cause__ is None


@pytest.mark.skipif(not DATABASE_URL, reason="INTENDANT_TEST_DATABASE_URL absent")
def test_postgres_database_not_in_utf8_is_refused() -> None:
    """En SQL_ASCII, le checkpointer perd les reprises sans erreur : la base est refusée."""
    assert DATABASE_URL is not None
    admin = psycopg.Connection.connect(DATABASE_URL, autocommit=True)
    with admin:
        exists = admin.execute("SELECT 1 FROM pg_database WHERE datname = 'intendant_ascii'")
        if exists.fetchone() is None:
            admin.execute("CREATE DATABASE intendant_ascii ENCODING 'SQL_ASCII' TEMPLATE template0")
    url = DATABASE_URL.rsplit("/", 1)[0] + "/intendant_ascii"

    with pytest.raises(CheckpointStoreError, match="UTF8"):
        postgres_store(url)


# Graphe générique « enregistrer, puis attendre » (point d'entrée du produit A, S14)


def test_waiting_workflow_records_then_pauses_and_survives_a_restart(harness: Harness) -> None:
    run_id = UuidRunIds().new(WAITING)
    state = harness.runner.start(run_id, RunRequest(WAITING, "fr", {"cle": "fr/abc", "x": "1"}))

    assert (state.status, state.step) == (RunStatus.EN_ATTENTE, "attente")
    assert harness.steps(run_id) == [("enregistrement", "termine")]
    resumed = harness.restart().runner.resume(run_id, Decision.APPROUVE)
    assert resumed.status is RunStatus.TERMINE


def test_waiting_workflow_keeps_only_the_inputs_it_expects(harness: Harness) -> None:
    run_id = UuidRunIds().new(WAITING)
    harness.runner.start(
        run_id, RunRequest(WAITING, "fr", {"cle": "fr/abc", "expediteur": "a@b.test", "x": "1"})
    )

    saved = harness.store.saver.get_tuple({"configurable": {"thread_id": run_id}})
    assert saved is not None
    assert saved.checkpoint["channel_values"]["inputs"] == {
        "cle": "fr/abc",
        "expediteur": "a@b.test",
    }


def test_waiting_workflow_requires_its_inputs(harness: Harness) -> None:
    with pytest.raises(InvalidRunRequestError, match="cle"):
        harness.runner.start("r-1", RunRequest(WAITING, "fr", {}))


# Graphe générique avec une étape produit avant l'attente (produit A, S15)


def _data(harness: Harness, run_id: str) -> object:
    saved = harness.store.saver.get_tuple({"configurable": {"thread_id": run_id}})
    assert saved is not None
    return saved.checkpoint["channel_values"].get("data")


def test_a_product_step_routes_to_the_wait_it_chooses_and_keeps_its_data(
    harness: Harness,
) -> None:
    run_id = UuidRunIds().new(ROUTED)
    state = harness.runner.start(run_id, RunRequest(ROUTED, "fr", {"cle": "fr/ok"}))

    assert (state.status, state.step) == (RunStatus.EN_ATTENTE, "attente_controles")
    assert harness.steps(run_id) == [("enregistrement", "termine"), ("lecture", "lue")]
    assert _data(harness, run_id) == {"uo": "fr", "montant": "12.50"}
    resumed = harness.restart().runner.resume(run_id, Decision.APPROUVE)
    assert resumed.status is RunStatus.TERMINE
    assert harness.steps(run_id)[-1] == ("attente_controles", "approuve")


def test_a_product_step_can_fall_back_to_the_default_wait(harness: Harness) -> None:
    run_id = UuidRunIds().new(ROUTED)
    state = harness.runner.start(run_id, RunRequest(ROUTED, "fr", {"cle": "fr/abc"}))

    assert (state.status, state.step) == (RunStatus.EN_ATTENTE, "attente")
    assert harness.steps(run_id)[-1] == ("lecture", "non_lue")


def test_a_product_step_can_end_the_run(harness: Harness) -> None:
    run_id = UuidRunIds().new(ROUTED)
    state = harness.runner.start(run_id, RunRequest(ROUTED, "fr", {"cle": "fr/non"}))

    assert state.status is RunStatus.TERMINE
    assert harness.steps(run_id) == [("enregistrement", "termine"), ("lecture", "refuse")]


def test_a_failing_product_step_fails_the_run_without_auditing_it(harness: Harness) -> None:
    run_id = UuidRunIds().new(ROUTED)
    with pytest.raises(RuntimeError):
        harness.runner.start(run_id, RunRequest(ROUTED, "fr", {"cle": "fr/boom"}))

    state = harness.runner.state(run_id)
    assert (state.status, state.step) == (RunStatus.ECHEC, "lecture")
    assert harness.steps(run_id) == [("enregistrement", "termine")]


def test_a_product_step_must_route_to_a_declared_wait() -> None:
    with pytest.raises(ValueError, match="attente"):
        waiting_definition(
            ROUTED,
            "enregistrement",
            "attente",
            ["cle"],
            step=ProductStep("lecture", _route, ("attente",)),
        )
