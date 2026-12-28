"""The steps of a check and where it pauses. See docs/adr/0003-langgraph-state.md."""

# LangGraph and LangSmith leave some of their own types incomplete.
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false
# pyright: reportUnknownVariableType=false

from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from enum import StrEnum
from typing import TypedDict

import psycopg
import structlog
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt
from langsmith import tracing_context

from coverlane.application.approvals import Decision, find_decision, needs_decision
from coverlane.application.drafts import Writer, save_draft, undrafted_brief
from coverlane.application.email import EmailSender, mark_email_sent, queue_email, unsent_email
from coverlane.application.email_writer import standard_email, write_email
from coverlane.application.errors import CheckError
from coverlane.application.evaluation import evaluate_certificate
from coverlane.application.fields import (
    CertificateReader,
    find_confirmed_fields,
    save_fields,
    unread_certificate,
)
from coverlane.application.jobs import ClaimedJob, LeaseLostError
from coverlane.application.llm import Llm
from coverlane.application.samples import SavedReplies, is_sample

_logger = structlog.get_logger(__name__)


class Pause(StrEnum):
    """What a run is waiting for a person to do."""

    CONFIRM_FIELDS = "confirm_fields"
    DECIDE_ON_EMAIL = "decide_on_email"


class CheckState(TypedDict, total=False):
    """Saved after every step, so it holds only what decides the next one."""

    has_issues: bool
    needs_decision: bool
    approved: bool


@dataclass(frozen=True)
class StepContext:
    """What every step needs. LangGraph does not save it."""

    job: ClaimedJob
    transaction: Callable[[], AbstractContextManager[psycopg.Connection]]
    certificate_reader: CertificateReader
    llm: Llm
    email_sender: EmailSender
    # Runs once the fields are saved, which is where a run can be made to crash (ADR 20).
    after_reading: Callable[[], None] = lambda: None


class StepFailedError(Exception):
    """A step failed. Holds only the type of the original error."""


def run_workflow(checkpointer: BaseCheckpointSaver[str], context: StepContext) -> Pause | None:
    """Start the run or continue it from its last saved step.

    Return what it is waiting for, or None if it finished.
    """
    graph = _build_graph(checkpointer)
    config: RunnableConfig = {"configurable": {"thread_id": str(context.job.check_run_id)}}
    is_new = graph.get_state(config).created_at is None
    # LangSmith would otherwise upload the run if its environment variables are set.
    with tracing_context(enabled=False):
        result = graph.invoke(
            {} if is_new else None, config, context=context, durability="sync", version="v2"
        )
    return Pause(result.interrupts[0].value) if result.interrupts else None


def _build_graph(
    checkpointer: BaseCheckpointSaver[str],
) -> CompiledStateGraph[CheckState, StepContext, CheckState, CheckState]:
    graph = StateGraph(CheckState, context_schema=StepContext)
    graph.add_node("extract_fields", _extract_fields)
    graph.add_node("await_confirmation", _await_confirmation)
    graph.add_node("evaluate", _evaluate)
    graph.add_node("draft_email", _draft_email)
    graph.add_node("await_decision", _await_decision)
    graph.add_node("queue_email", _queue_email)
    graph.add_node("send_email", _send_email)
    graph.add_edge(START, "extract_fields")
    graph.add_edge("extract_fields", "await_confirmation")
    graph.add_edge("await_confirmation", "evaluate")
    graph.add_conditional_edges("evaluate", _after_evaluation, ["draft_email", END])
    graph.add_conditional_edges("draft_email", _after_draft, ["await_decision", END])
    graph.add_conditional_edges("await_decision", _after_decision, ["queue_email", END])
    graph.add_edge("queue_email", "send_email")
    graph.add_edge("send_email", END)
    return graph.compile(checkpointer=checkpointer)


def _extract_fields(state: CheckState, runtime: Runtime[StepContext]) -> None:
    context = runtime.context
    with _step(context) as connection:
        file = unread_certificate(connection, context.job)
    if file is None:
        return
    # No transaction is open here, because reading takes many seconds.
    with _without_error_details():
        reading = context.certificate_reader.read(file)
    with _step(context) as connection:
        save_fields(connection, context.job, reading)
    with _without_error_details():
        context.after_reading()


def _await_confirmation(state: CheckState, runtime: Runtime[StepContext]) -> None:
    # Like the decision below, the confirmation comes from our own table.
    with _step(runtime.context) as connection:
        is_confirmed = find_confirmed_fields(connection, runtime.context.job) is not None
    if not is_confirmed:
        interrupt(Pause.CONFIRM_FIELDS.value)


def _evaluate(state: CheckState, runtime: Runtime[StepContext]) -> CheckState:
    with _step(runtime.context) as connection:
        return {"has_issues": evaluate_certificate(connection, runtime.context.job)}


def _after_evaluation(state: CheckState) -> str:
    return "draft_email" if state.get("has_issues") else END


def _draft_email(state: CheckState, runtime: Runtime[StepContext]) -> CheckState:
    context = runtime.context
    with _step(context) as connection:
        brief = undrafted_brief(connection, context.job)
        uses_saved_replies = is_sample(connection, context.job)
        result: CheckState = {"needs_decision": needs_decision(connection, context.job)}
    if brief is None:
        return result
    llm, writer = (
        (SavedReplies(), Writer.SAVED) if uses_saved_replies else (context.llm, Writer.LLM)
    )
    # No transaction is open here, because the LLM can take many seconds.
    with _without_error_details():
        try:
            email = write_email(llm, brief)
        except CheckError as problem:
            # The findings are ready, so the check does not wait for an LLM to word them.
            _logger.warning("standard_email_used", reason=problem.reason)
            email, writer = standard_email(brief), Writer.STANDARD
    with _step(context) as connection:
        save_draft(connection, context.job, email, writer)
    return result


def _after_draft(state: CheckState) -> str:
    return "await_decision" if state.get("needs_decision") else END


def _await_decision(state: CheckState, runtime: Runtime[StepContext]) -> CheckState:
    # The decision comes from our table, not from LangGraph, so this step can run any number of
    # times and pauses only while there is none.
    with _step(runtime.context) as connection:
        decision = find_decision(connection, runtime.context.job)
    if decision is None:
        interrupt(Pause.DECIDE_ON_EMAIL.value)
    return {"approved": decision is Decision.APPROVED}


def _after_decision(state: CheckState) -> str:
    return "queue_email" if state.get("approved") else END


def _queue_email(state: CheckState, runtime: Runtime[StepContext]) -> None:
    with _step(runtime.context) as connection:
        queue_email(connection, runtime.context.job)


def _send_email(state: CheckState, runtime: Runtime[StepContext]) -> None:
    context = runtime.context
    with _step(context) as connection:
        email = unsent_email(connection, context.job)
    if email is None:
        return
    # No transaction is open here, so a slow provider does not hold the job's lock. After a crash
    # before the next save, the email is sent again with the same key.
    with _without_error_details():
        message_id = context.email_sender.send(email)
    with _step(context) as connection:
        mark_email_sent(connection, context.job, message_id)


@contextmanager
def _step(context: StepContext) -> Generator[psycopg.Connection]:
    with _without_error_details(), context.transaction() as connection:
        yield connection


@contextmanager
def _without_error_details() -> Generator[None]:
    """Replace any error that could hold customer data with one that holds only its type.

    LangGraph saves the error of a failed step, and the message could contain customer data.
    """
    try:
        yield
    except (LeaseLostError, CheckError):
        raise
    except Exception as error:  # noqa: BLE001 - raised again without its message
        raise StepFailedError(type(error).__name__) from None
