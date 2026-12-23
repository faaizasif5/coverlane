"""Interrupts a run just after a chosen save, before LangGraph records that the step finished."""

from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from uuid import UUID

import psycopg
from psycopg_pool import ConnectionPool

from coverlane.infrastructure import fake_inbox
from coverlane.infrastructure.database import organization_transaction
from coverlane.worker import handler

Transaction = Callable[[ConnectionPool, UUID], AbstractContextManager[psycopg.Connection]]

# Everything the workflow saves goes through these. The email provider has its own.
MODULES = (handler, fake_inbox)

# Before the rules run, the saves are: look for saved fields, look for the confirmation.
SAVES_BEFORE_RULES = 2
# After approval, the saves are: read the decision, queue, read the email, send, mark as sent.
SAVES_AFTER_APPROVAL = 5
SENT_BUT_NOT_MARKED = 4


class CrashError(BaseException):
    """Stands in for a killed process, so no error handling may catch it."""


def interrupted_after(saves: int, interrupt: Callable[[], None]) -> Transaction:
    done = 0

    @contextmanager
    def transaction(pool: ConnectionPool, organization_id: UUID) -> Generator[psycopg.Connection]:
        nonlocal done
        with organization_transaction(pool, organization_id) as connection:
            yield connection
        done += 1
        if done == saves:
            interrupt()

    return transaction
