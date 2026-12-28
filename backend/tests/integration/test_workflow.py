"""The graph pauses for approval, survives crashes and keeps customer data out of checkpoints."""

import json
from collections.abc import Generator
from contextlib import contextmanager
from datetime import timedelta
from functools import partial
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Event, Thread
from uuid import UUID

import psycopg
import pytest
from crashes import (
    MODULES,
    SAVES_AFTER_APPROVAL,
    SAVES_BEFORE_RULES,
    SENT_BUT_NOT_MARKED,
    CrashError,
    interrupted_after,
)
from langgraph.runtime import Runtime
from processes import REAL_WORKER, TEST_WORKER, kill_worker_after, process, wait_until
from psycopg_pool import ConnectionPool
from recorded import llm, reader, run_check
from runs import (
    EXPIRED,
    IN_FORCE,
    add_job,
    add_run,
    decisions,
    drafts,
    events,
    inbox,
    job_statuses,
    outbox,
    outcomes,
    read,
    run_status,
)
from tenants import Tenant, make_demo

from coverlane.application.approvals import Decision, decide
from coverlane.application.checks import retry_check
from coverlane.application.email import OutgoingEmail
from coverlane.application.jobs import MAX_ATTEMPTS, ClaimedJob, LeaseLostError, claim_job
from coverlane.application.llm import LlmError, LlmProblem, LlmReply, LlmRequest
from coverlane.domain.rules import Rule
from coverlane.infrastructure.checkpoints import create_checkpointer
from coverlane.infrastructure.database import create_pool, organization_transaction
from coverlane.infrastructure.fake_inbox import FakeInbox
from coverlane.logging import configure_logging
from coverlane.worker import handler
from coverlane.worker.runner import Worker
from coverlane.workflow import graph
from coverlane.workflow.graph import StepContext, run_workflow

UNTIL_PAUSED = ["certificate_evaluated", "email_drafted", "approval_requested"]
AFTER_APPROVAL = ["email_approved", "email_sent", "check_completed"]


@pytest.fixture
def run_id(admin: psycopg.Connection, tenant: Tenant) -> UUID:
    """A demo's run with an issue whose job is waiting in the queue."""
    make_demo(admin, tenant)
    run_id = add_run(admin, tenant, as_of=EXPIRED)
    add_job(admin, tenant, run_id)
    return run_id


def decide_as_person(
    admin: psycopg.Connection, api_url: str, tenant: Tenant, run_id: UUID, decision: Decision
) -> None:
    (draft_id,) = drafts(admin, run_id)
    assert isinstance(draft_id, UUID)
    with (
        create_pool(api_url, max_size=1) as pool,
        organization_transaction(pool, tenant.organization_id) as connection,
    ):
        decide(connection, tenant.organization_id, run_id, draft_id, decision=decision, actor="Sam")


def saved_progress(admin: psycopg.Connection) -> bytes:
    """Everything LangGraph has saved, for searching."""
    return b"".join(
        bytes(value)
        for (value,) in admin.execute(
            """
            SELECT convert_to(checkpoint::text || metadata::text, 'UTF8') FROM langgraph.checkpoints
            UNION ALL SELECT blob FROM langgraph.checkpoint_writes
            UNION ALL SELECT blob FROM langgraph.checkpoint_blobs WHERE blob IS NOT NULL
            """
        )
    )


def test_a_certificate_without_issues_finishes_without_a_person(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    run_id = add_run(admin, tenant, as_of=IN_FORCE)
    add_job(admin, tenant, run_id)

    Worker(worker_pool, run_check).run_next_job()

    assert run_status(admin, run_id) == "completed"
    assert outcomes(admin, run_id) == ["pass"] * len(Rule)
    assert drafts(admin, run_id) == []
    assert events(admin, run_id) == ["certificate_evaluated", "check_completed"]


@pytest.mark.parametrize("decision", list(Decision))
def test_a_certificate_with_issues_waits_for_a_decision(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_url: str,
    tenant: Tenant,
    run_id: UUID,
    decision: Decision,
) -> None:
    worker = Worker(worker_pool, run_check)

    worker.run_next_job()
    assert run_status(admin, run_id) == "awaiting_approval"
    assert job_statuses(admin, run_id) == ["completed"]
    assert worker.run_next_job() is False

    decide_as_person(admin, api_url, tenant, run_id, decision)
    worker.run_next_job()

    assert run_status(admin, run_id) == "completed"
    assert job_statuses(admin, run_id) == ["completed", "completed"]
    assert len(drafts(admin, run_id)) == 1
    if decision is Decision.APPROVED:
        assert inbox(admin, run_id) == ["office@example.com"]
        assert events(admin, run_id) == [*UNTIL_PAUSED, *AFTER_APPROVAL]
    else:
        assert inbox(admin, run_id) == outbox(admin, run_id) == []
        assert events(admin, run_id) == [*UNTIL_PAUSED, "email_rejected", "check_completed"]


def test_with_an_account_a_check_ends_with_its_result(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    """The person decides for themselves whether to use the email (ADR 39)."""
    run_id = add_run(admin, tenant, as_of=EXPIRED)
    add_job(admin, tenant, run_id)

    Worker(worker_pool, run_check).run_next_job()

    assert run_status(admin, run_id) == "completed"
    assert events(admin, run_id) == ["certificate_evaluated", "email_drafted", "check_completed"]
    assert len(drafts(admin, run_id)) == 1
    assert decisions(admin, run_id) == outbox(admin, run_id) == inbox(admin, run_id) == []


# The saves are: findings, look for a draft, save the draft.
@pytest.mark.parametrize("saves", range(1, SAVES_BEFORE_RULES + 4))
def test_with_an_account_a_crash_after_any_save_changes_nothing(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    tenant: Tenant,
    monkeypatch: pytest.MonkeyPatch,
    saves: int,
) -> None:
    def crash() -> None:
        raise CrashError

    run_id = add_run(admin, tenant, as_of=EXPIRED)
    add_job(admin, tenant, run_id)
    worker = Worker(worker_pool, run_check)
    with monkeypatch.context() as patch:
        transaction = interrupted_after(saves, crash)
        patch.setattr(handler, "organization_transaction", transaction)
        with pytest.raises(CrashError):
            worker.run_next_job()
    assert run_status(admin, run_id) == "queued"
    admin.execute("UPDATE app.jobs SET lease_expires_at = now() WHERE status = 'running'")

    worker.run_next_job()

    assert run_status(admin, run_id) == "completed"
    assert events(admin, run_id) == ["certificate_evaluated", "email_drafted", "check_completed"]


def test_with_an_account_a_check_that_already_waits_can_still_be_decided(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_url: str,
    tenant: Tenant,
    run_id: UUID,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The version before ADR 39 always paused here, and saved nothing about whether to."""
    worker = Worker(worker_pool, run_check)
    draft = graph._draft_email  # pyright: ignore[reportPrivateUsage]

    def draft_as_before(state: graph.CheckState, runtime: Runtime[StepContext]) -> graph.CheckState:
        draft(state, runtime)
        return {}

    def always_wait(_: graph.CheckState) -> str:
        return "await_decision"

    with monkeypatch.context() as earlier:
        earlier.setattr(graph, "_draft_email", draft_as_before)
        earlier.setattr(graph, "_after_draft", always_wait)
        worker.run_next_job()
    assert run_status(admin, run_id) == "awaiting_approval"
    admin.execute(
        "UPDATE app.organizations SET ends_at = NULL WHERE id = %s", [tenant.organization_id]
    )

    decide_as_person(admin, api_url, tenant, run_id, Decision.APPROVED)
    worker.run_next_job()

    assert run_status(admin, run_id) == "completed"
    assert events(admin, run_id) == [*UNTIL_PAUSED, *AFTER_APPROVAL]


def test_a_job_without_a_decision_pauses_again(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant, run_id: UUID
) -> None:
    """As after a crash between saving the pause and completing the job."""
    worker = Worker(worker_pool, run_check)
    worker.run_next_job()
    admin.execute("UPDATE app.check_runs SET status = 'queued' WHERE id = %s", [run_id])
    add_job(admin, tenant, run_id)

    worker.run_next_job()

    assert run_status(admin, run_id) == "awaiting_approval"
    assert len(drafts(admin, run_id)) == 1


def test_a_crash_after_the_last_step_does_not_repeat_it(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    """LangGraph has saved the finished run, but the run's status and job were not saved."""
    run_id = add_run(admin, tenant, as_of=IN_FORCE)
    add_job(admin, tenant, run_id)
    with worker_pool.connection() as connection:
        job = claim_job(connection, "crashed", timedelta(0))
    assert job is not None
    run_check(worker_pool, job)
    assert run_status(admin, run_id) == "queued"

    Worker(worker_pool, run_check).run_next_job()

    assert run_status(admin, run_id) == "completed"
    assert events(admin, run_id) == ["certificate_evaluated", "check_completed"]


def test_a_step_that_failed_once_runs_again(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    run_id: UUID,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_arguments: object) -> None:
        raise ValueError

    worker = Worker(worker_pool, run_check)
    with monkeypatch.context() as patch:
        patch.setattr(graph, "save_draft", fail)
        worker.run_next_job()
    assert job_statuses(admin, run_id) == ["queued"]
    admin.execute("UPDATE app.jobs SET available_at = now() WHERE status = 'queued'")

    worker.run_next_job()

    assert run_status(admin, run_id) == "awaiting_approval"
    assert events(admin, run_id) == UNTIL_PAUSED


# The saves are: findings, look for a draft, save the draft.
@pytest.mark.parametrize(("saves", "done"), [(1, 1), (2, 1), (3, 2)])
def test_a_worker_killed_before_approval_is_replaced(
    admin: psycopg.Connection, worker_url: str, run_id: UUID, saves: int, done: int
) -> None:
    kill_worker_after(SAVES_BEFORE_RULES + saves, worker_url)
    assert run_status(admin, run_id) == "queued"
    assert events(admin, run_id) == UNTIL_PAUSED[:done]

    with process([*TEST_WORKER, worker_url]):
        wait_until(lambda: run_status(admin, run_id) == "awaiting_approval")

    assert len(outcomes(admin, run_id)) == len(Rule)
    assert len(drafts(admin, run_id)) == 1
    assert events(admin, run_id) == UNTIL_PAUSED


@pytest.mark.parametrize(
    ("saves", "messages"),
    [
        pytest.param(1, [], id="after approval"),
        pytest.param(
            SENT_BUT_NOT_MARKED, ["office@example.com"], id="after sending but before saving"
        ),
    ],
)
def test_a_worker_killed_after_approval_sends_exactly_one_email(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    worker_url: str,
    api_url: str,
    tenant: Tenant,
    run_id: UUID,
    saves: int,
    messages: list[object],
) -> None:
    Worker(worker_pool, run_check).run_next_job()
    decide_as_person(admin, api_url, tenant, run_id, Decision.APPROVED)

    kill_worker_after(saves, worker_url)
    assert run_status(admin, run_id) == "queued"
    assert inbox(admin, run_id) == messages
    assert outbox(admin, run_id) in ([], ["pending"])

    with process([*TEST_WORKER, worker_url]):
        wait_until(lambda: run_status(admin, run_id) == "completed")

    assert inbox(admin, run_id) == ["office@example.com"]
    assert outbox(admin, run_id) == ["sent"]
    assert decisions(admin, run_id) == ["approved"]
    assert events(admin, run_id) == [*UNTIL_PAUSED, *AFTER_APPROVAL]


@pytest.mark.parametrize("saves", range(1, SAVES_AFTER_APPROVAL + 1))
def test_a_crash_after_any_save_sends_exactly_one_email(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_url: str,
    tenant: Tenant,
    run_id: UUID,
    monkeypatch: pytest.MonkeyPatch,
    saves: int,
) -> None:
    def crash() -> None:
        raise CrashError

    worker = Worker(worker_pool, run_check)
    worker.run_next_job()
    decide_as_person(admin, api_url, tenant, run_id, Decision.APPROVED)

    with monkeypatch.context() as patch:
        transaction = interrupted_after(saves, crash)
        for module in MODULES:
            patch.setattr(module, "organization_transaction", transaction)
        with pytest.raises(CrashError):
            worker.run_next_job()
    assert run_status(admin, run_id) == "queued"
    admin.execute("UPDATE app.jobs SET lease_expires_at = now() WHERE status = 'running'")
    worker.run_next_job()

    assert run_status(admin, run_id) == "completed"
    assert inbox(admin, run_id) == ["office@example.com"]
    assert outbox(admin, run_id) == ["sent"]
    assert events(admin, run_id) == [*UNTIL_PAUSED, *AFTER_APPROVAL]


def test_an_email_that_sends_but_times_out_is_sent_once(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_url: str,
    tenant: Tenant,
    run_id: UUID,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The error names the address, which must not reach the logs or the checkpoints."""
    send = FakeInbox.send

    def send_then_time_out(self: FakeInbox, email: OutgoingEmail) -> str:
        send(self, email)
        raise TimeoutError(f"no reply for {email.recipient}")

    configure_logging("INFO")
    worker = Worker(worker_pool, run_check)
    worker.run_next_job()
    decide_as_person(admin, api_url, tenant, run_id, Decision.APPROVED)
    with monkeypatch.context() as patch:
        patch.setattr(FakeInbox, "send", send_then_time_out)
        worker.run_next_job()
    assert job_statuses(admin, run_id) == ["completed", "queued"]
    assert inbox(admin, run_id) == ["office@example.com"]
    admin.execute("UPDATE app.jobs SET available_at = now() WHERE status = 'queued'")

    worker.run_next_job()

    assert run_status(admin, run_id) == "completed"
    assert inbox(admin, run_id) == ["office@example.com"]
    logs = capsys.readouterr().out
    assert '"error_type": "TimeoutError"' in logs
    assert "office@example.com" not in logs
    saved = saved_progress(admin)
    assert b"TimeoutError" in saved
    assert b"office@example.com" not in saved


def test_trying_a_check_again_after_approval_sends_one_email(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_url: str,
    tenant: Tenant,
    run_id: UUID,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The email was sent, but every attempt failed before the run could record it."""
    send = FakeInbox.send

    def send_then_time_out(self: FakeInbox, email: OutgoingEmail) -> str:
        send(self, email)
        raise TimeoutError

    worker = Worker(worker_pool, run_check)
    worker.run_next_job()
    decide_as_person(admin, api_url, tenant, run_id, Decision.APPROVED)
    admin.execute("UPDATE app.jobs SET attempts = %s WHERE status = 'queued'", [MAX_ATTEMPTS - 1])
    with monkeypatch.context() as patch:
        patch.setattr(FakeInbox, "send", send_then_time_out)
        worker.run_next_job()
    assert run_status(admin, run_id) == "failed"

    with (
        create_pool(api_url, max_size=1) as pool,
        organization_transaction(pool, tenant.organization_id) as connection,
    ):
        retry_check(connection, tenant.organization_id, run_id, actor="Sam")
    worker.run_next_job()

    assert run_status(admin, run_id) == "completed"
    assert inbox(admin, run_id) == ["office@example.com"]
    assert outbox(admin, run_id) == ["sent"]


def test_the_email_goes_to_the_address_that_was_approved(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_url: str,
    tenant: Tenant,
    run_id: UUID,
) -> None:
    worker = Worker(worker_pool, run_check)
    worker.run_next_job()
    decide_as_person(admin, api_url, tenant, run_id, Decision.APPROVED)
    admin.execute("UPDATE app.vendors SET contact_email = 'someone.else@example.com'")

    worker.run_next_job()

    assert inbox(admin, run_id) == ["office@example.com"]


def test_a_repeated_job_sends_nothing_more(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_url: str,
    tenant: Tenant,
    run_id: UUID,
) -> None:
    worker = Worker(worker_pool, run_check)
    worker.run_next_job()
    decide_as_person(admin, api_url, tenant, run_id, Decision.APPROVED)
    worker.run_next_job()
    add_job(admin, tenant, run_id)

    assert worker.run_next_job() is True

    assert inbox(admin, run_id) == ["office@example.com"]
    assert events(admin, run_id) == [*UNTIL_PAUSED, *AFTER_APPROVAL]


def test_a_stale_worker_that_saves_progress_late_only_repeats_work(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_url: str,
    tenant: Tenant,
    run_id: UUID,
) -> None:
    """LangGraph does not check our lease, so a stale worker can move the saved progress back."""
    frozen, wake_up = Event(), Event()
    with worker_pool.connection() as connection:
        job = claim_job(connection, "stale", timedelta(minutes=1))
    assert job is not None

    @contextmanager
    def freeze_after_saving() -> Generator[psycopg.Connection]:
        with organization_transaction(worker_pool, tenant.organization_id) as connection:
            yield connection
        saves.append(None)
        if len(saves) == SAVES_BEFORE_RULES + 1:
            frozen.set()
            assert wake_up.wait(timeout=20)

    saves: list[None] = []
    errors: list[type[BaseException]] = []

    def work_as_stale() -> None:
        try:
            run_workflow(
                create_checkpointer(worker_pool),
                StepContext(
                    job,
                    freeze_after_saving,
                    reader,
                    llm,
                    FakeInbox(worker_pool, tenant.organization_id),
                ),
            )
        except LeaseLostError as error:
            errors.append(type(error))

    def latest_step() -> list[object]:
        return read(
            admin,
            """
            SELECT metadata ->> 'step' FROM langgraph.checkpoints WHERE thread_id = %s::text
            ORDER BY checkpoint_id DESC LIMIT 1
            """,
            run_id,
        )

    stale = Thread(target=work_as_stale)
    stale.start()
    assert frozen.wait(timeout=20)
    admin.execute("UPDATE app.jobs SET lease_expires_at = now() WHERE id = %s", [job.id])
    worker = Worker(worker_pool, run_check)
    worker.run_next_job()
    assert latest_step() == ["4"]

    wake_up.set()
    stale.join(timeout=20)
    assert errors == [LeaseLostError]
    assert latest_step() == ["3"]

    decide_as_person(admin, api_url, tenant, run_id, Decision.APPROVED)
    worker.run_next_job()

    assert run_status(admin, run_id) == "completed"
    assert len(outcomes(admin, run_id)) == len(Rule)
    assert len(drafts(admin, run_id)) == 1
    assert events(admin, run_id) == [*UNTIL_PAUSED, *AFTER_APPROVAL]


def test_a_stale_worker_that_sends_late_adds_no_email(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_url: str,
    tenant: Tenant,
    run_id: UUID,
) -> None:
    """It has already read the unsent email when another worker takes over and sends it."""
    worker = Worker(worker_pool, run_check)
    worker.run_next_job()
    decide_as_person(admin, api_url, tenant, run_id, Decision.APPROVED)
    with worker_pool.connection() as connection:
        job = claim_job(connection, "stale", timedelta(minutes=1))
    assert job is not None

    def lose_the_job() -> None:
        admin.execute("UPDATE app.jobs SET lease_expires_at = now() WHERE id = %s", [job.id])
        worker.run_next_job()
        assert outbox(admin, run_id) == ["sent"]

    transaction = interrupted_after(SENT_BUT_NOT_MARKED - 1, lose_the_job)
    context = StepContext(
        job,
        lambda: transaction(worker_pool, tenant.organization_id),
        reader,
        llm,
        FakeInbox(worker_pool, tenant.organization_id),
    )
    with pytest.raises(LeaseLostError):
        run_workflow(create_checkpointer(worker_pool), context)

    assert run_status(admin, run_id) == "completed"
    assert inbox(admin, run_id) == ["office@example.com"]
    assert events(admin, run_id) == [*UNTIL_PAUSED, *AFTER_APPROVAL]


class AnsweringLlm:
    """Gives one answer, whatever it is asked."""

    def __init__(self, answer: str | LlmProblem) -> None:
        self._answer = answer

    def complete(self, request: LlmRequest) -> LlmReply:
        if isinstance(self._answer, LlmProblem):
            raise LlmError(self._answer)
        return LlmReply(self._answer, input_tokens=0, output_tokens=0)


def saved_drafts(admin: psycopg.Connection, run_id: UUID) -> list[tuple[str, str, str]]:
    return admin.execute(
        "SELECT written_by, recipient, body FROM app.email_drafts WHERE check_run_id = %s", [run_id]
    ).fetchall()


def test_the_llm_writes_the_email_a_person_approves(
    admin: psycopg.Connection, worker_pool: ConnectionPool, run_id: UUID
) -> None:
    Worker(worker_pool, run_check).run_next_job()

    ((written_by, recipient, body),) = saved_drafts(admin, run_id)
    assert (written_by, recipient) == ("llm", "office@example.com")
    assert "Jun 30, 2027" in body
    assert body.endswith("Sample General Contractors Inc.\n")


WRONG_DATE = json.dumps(
    {
        "subject": "Update needed",
        "opening": "Acme Roofing needs a change.",
        "requests": [{"issue": 1, "text": "It expired on 2027-06-29."}],
        "closing": "Please reply.",
    }
)


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        *[pytest.param(problem, problem.value, id=problem.value) for problem in LlmProblem],
        pytest.param("Acme Roofing", "invalid_reply", id="not JSON"),
        pytest.param(WRONG_DATE, "missing_fact", id="wrong date"),
    ],
)
def test_without_a_usable_draft_the_email_has_fixed_wording(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    run_id: UUID,
    capsys: pytest.CaptureFixture[str],
    answer: str | LlmProblem,
    reason: str,
) -> None:
    configure_logging("INFO")

    Worker(worker_pool, partial(handler.run_check, reader, AnsweringLlm(answer))).run_next_job()

    assert run_status(admin, run_id) == "awaiting_approval"
    assert events(admin, run_id) == UNTIL_PAUSED
    ((written_by, recipient, body),) = saved_drafts(admin, run_id)
    assert (written_by, recipient) == ("standard", "office@example.com")
    assert "- General liability expired on Jun 30, 2027." in body
    logs = capsys.readouterr().out
    assert f'"reason": "{reason}"' in logs
    for text in ("Acme", "2027-06-29"):
        assert text not in logs
        assert text.encode() not in saved_progress(admin)


def test_an_unexpected_error_while_writing_leaks_nothing(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    run_id: UUID,
    capsys: pytest.CaptureFixture[str],
) -> None:
    class BrokenLlm:
        def complete(self, request: LlmRequest) -> LlmReply:
            raise ValueError("Acme Roofing policy GL-1")

    configure_logging("INFO")

    Worker(worker_pool, partial(handler.run_check, reader, BrokenLlm())).run_next_job()

    assert job_statuses(admin, run_id) == ["queued"]
    assert drafts(admin, run_id) == []
    assert "Acme" not in capsys.readouterr().out
    assert b"Acme" not in saved_progress(admin)


def test_checkpoints_hold_no_error_text_or_lease_token(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    run_id: UUID,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    tokens: list[UUID] = []

    def fail(_connection: psycopg.Connection, job: ClaimedJob, *_draft: object) -> None:
        tokens.append(job.lease_token)
        raise ValueError("Acme Roofing policy GL-1")

    monkeypatch.setattr(graph, "save_draft", fail)
    configure_logging("INFO")

    Worker(worker_pool, run_check).run_next_job()

    saved = saved_progress(admin)
    assert b"ValueError" in saved
    assert b"Acme" not in saved
    assert str(tokens[0]).encode() not in saved
    assert tokens[0].bytes not in saved
    logs = capsys.readouterr().out
    assert '"error_type": "ValueError"' in logs
    assert "Acme" not in logs


def test_runs_are_never_sent_to_langsmith(
    admin: psycopg.Connection, worker_url: str, run_id: UUID
) -> None:
    requests: list[str] = []

    class LangSmith(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            requests.append(self.path)
            self.send_error(503)

        do_POST = do_GET

        def log_message(self, format: str, *args: object) -> None:
            pass

    with HTTPServer(("127.0.0.1", 0), LangSmith) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        with process(
            REAL_WORKER,
            WORKER_DATABASE_URL=worker_url,
            LANGSMITH_TRACING="true",
            LANGSMITH_API_KEY="unused",
            LANGSMITH_ENDPOINT=f"http://127.0.0.1:{server.server_port}",
        ):
            wait_until(lambda: run_status(admin, run_id) == "awaiting_approval")
            # Long enough for LangSmith's background upload to start.
            Event().wait(3)
        server.shutdown()

    assert requests == []
