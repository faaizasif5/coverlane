"""The steps of a check and where it pauses. See docs/adr/0003-langgraph-and-domain-tables.md."""

# LangGraph and LangSmith leave some of their own types incomplete.
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false
# pyright: reportUnknownVariableType=false

from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from typing import TypedDict

import psycopg
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt
from langsmith import tracing_context

from coverlane.application.approvals import Decision, find_decision
from coverlane.application.drafts import draft_email
from coverlane.application.email import EmailSender, mark_email_sent, queue_email, unsent_email
from coverlane.application.evaluation import evaluate_certificate
from coverlane.application.jobs import ClaimedJob, LeaseLostError


class CheckState(TypedDict, total=False):
    """Saved after every step, so it holds only what decides the next one."""

    has_issues: bool
    approved: bool


@dataclass(frozen=True)
class StepContext:
    """What every step needs. LangGraph does not save it."""

    job: ClaimedJob
    transaction: Callable[[], AbstractContextManager[psycopg.Connection]]
    email_sender: EmailSender


class StepFailedError(Exception):
    """A step failed. Holds only the type of the original error."""


def run_workflow(checkpointer: BaseCheckpointSaver[str], context: StepContext) -> bool:
    """Start the run or continue it from its last saved step.

    Return whether it finished. If not, it is waiting for a person's decision.
    """
    graph = _build_graph(checkpointer)
    config: RunnableConfig = {"configurable": {"thread_id": str(context.job.check_run_id)}}
    is_new = graph.get_state(config).created_at is None
    # LangSmith would otherwise upload the run if its environment variables are set.
    with tracing_context(enabled=False):
        result = graph.invoke(
            {} if is_new else None, config, context=context, durability="sync", version="v2"
        )
    return not result.interrupts


def _build_graph(
    checkpointer: BaseCheckpointSaver[str],
) -> CompiledStateGraph[CheckState, StepContext, CheckState, CheckState]:
    graph = StateGraph(CheckState, context_schema=StepContext)
    graph.add_node("evaluate", _evaluate)
    graph.add_node("draft_email", _draft_email)
    graph.add_node("await_decision", _await_decision)
    graph.add_node("queue_email", _queue_email)
    graph.add_node("send_email", _send_email)
    graph.add_edge(START, "evaluate")
    graph.add_conditional_edges("evaluate", _after_evaluation, ["draft_email", END])
    graph.add_edge("draft_email", "await_decision")
    graph.add_conditional_edges("await_decision", _after_decision, ["queue_email", END])
    graph.add_edge("queue_email", "send_email")
    graph.add_edge("send_email", END)
    return graph.compile(checkpointer=checkpointer)


def _evaluate(state: CheckState, runtime: Runtime[StepContext]) -> CheckState:
    with _step(runtime.context) as connection:
        return {"has_issues": evaluate_certificate(connection, runtime.context.job)}


def _after_evaluation(state: CheckState) -> str:
    return "draft_email" if state.get("has_issues") else END


def _draft_email(state: CheckState, runtime: Runtime[StepContext]) -> None:
    with _step(runtime.context) as connection:
        draft_email(connection, runtime.context.job)


def _await_decision(state: CheckState, runtime: Runtime[StepContext]) -> CheckState:
    # The decision comes from our table, not from LangGraph, so this step can run any number of
    # times and pauses only while there is none.
    with _step(runtime.context) as connection:
        decision = find_decision(connection, runtime.context.job)
    if decision is None:
        interrupt("awaiting_decision")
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
    """Replace any error with one that holds only its type.

    LangGraph saves the error of a failed step, and the message could contain customer data.
    """
    try:
        yield
    except LeaseLostError:
        raise
    except Exception as error:  # noqa: BLE001 - raised again without its message
        raise StepFailedError(type(error).__name__) from None
