"""The graph pauses for approval, survives crashes and keeps customer data out of checkpoints."""

from collections.abc import Generator
from contextlib import contextmanager
from datetime import timedelta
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
from processes import REAL_WORKER, TEST_WORKER, kill_worker_after, process, wait_until
from psycopg_pool import ConnectionPool
from recorded import reader, run_check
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
from tenants import Tenant

from coverlane.application.approvals import Decision, decide
from coverlane.application.email import OutgoingEmail
from coverlane.application.jobs import ClaimedJob, LeaseLostError, claim_job
from coverlane.domain.rules import Rule
from coverlane.infrastructure.checkpoints import create_checkpointer
from coverlane.infrastructure.database import create_pool, organization_transaction
from coverlane.infrastructure.fake_inbox import FakeInbox
from coverlane.logging import configure_logging
from coverlane.worker.runner import Worker
from coverlane.workflow import graph
from coverlane.workflow.graph import StepContext, run_workflow

UNTIL_PAUSED = ["certificate_evaluated", "email_drafted", "approval_requested"]
AFTER_APPROVAL = ["email_approved", "email_sent", "check_completed"]


@pytest.fixture
def run_id(admin: psycopg.Connection, tenant: Tenant) -> UUID:
    """A run with an issue whose job is waiting in the queue."""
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
    def fail(_connection: psycopg.Connection, _job: ClaimedJob) -> None:
        raise ValueError

    worker = Worker(worker_pool, run_check)
    with monkeypatch.context() as patch:
        patch.setattr(graph, "draft_email", fail)
        worker.run_next_job()
    assert job_statuses(admin, run_id) == ["queued"]
    admin.execute("UPDATE app.jobs SET available_at = now() WHERE status = 'queued'")

    worker.run_next_job()

    assert run_status(admin, run_id) == "awaiting_approval"
    assert events(admin, run_id) == UNTIL_PAUSED


@pytest.mark.parametrize("saves", [1, 2])
def test_a_worker_killed_before_approval_is_replaced(
    admin: psycopg.Connection, worker_url: str, run_id: UUID, saves: int
) -> None:
    kill_worker_after(SAVES_BEFORE_RULES + saves, worker_url)
    assert run_status(admin, run_id) == "queued"
    assert events(admin, run_id) == UNTIL_PAUSED[:saves]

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
        FakeInbox(worker_pool, tenant.organization_id),
    )
    with pytest.raises(LeaseLostError):
        run_workflow(create_checkpointer(worker_pool), context)

    assert run_status(admin, run_id) == "completed"
    assert inbox(admin, run_id) == ["office@example.com"]
    assert events(admin, run_id) == [*UNTIL_PAUSED, *AFTER_APPROVAL]


def test_checkpoints_hold_no_error_text_or_lease_token(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    run_id: UUID,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    tokens: list[UUID] = []

    def fail(_connection: psycopg.Connection, job: ClaimedJob) -> None:
        tokens.append(job.lease_token)
        raise ValueError("Acme Roofing policy GL-1")

    monkeypatch.setattr(graph, "draft_email", fail)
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
