from collections.abc import Generator
from contextlib import contextmanager
from uuid import UUID

import psycopg
import structlog
from psycopg_pool import ConnectionPool

_CONNECT_TIMEOUT_SECONDS = 2
_POOL_TIMEOUT_SECONDS = 5
_QUERY_TIMEOUT_MS = 2_000

# Notice a silently lost network within about 25 seconds. The server's own query limits cannot
# reach us then, and the operating system could wait for hours.
_LOST_NETWORK_LIMITS = {
    "keepalives_idle": 10,
    "keepalives_interval": 5,
    "keepalives_count": 3,
    "tcp_user_timeout": 25_000,
}

_logger = structlog.get_logger(__name__)


def create_pool(database_url: str, *, max_size: int) -> ConnectionPool:
    """Return a closed pool. Use it as a context manager to open and close it."""
    return ConnectionPool(
        database_url,
        min_size=1,
        max_size=max_size,
        open=False,
        timeout=_POOL_TIMEOUT_SECONDS,
        # Replaces connections that a database restart has broken.
        check=ConnectionPool.check_connection,
        kwargs={"connect_timeout": _CONNECT_TIMEOUT_SECONDS, **_LOST_NETWORK_LIMITS},
    )


@contextmanager
def organization_transaction(
    pool: ConnectionPool, organization_id: UUID, *, is_snapshot: bool = False
) -> Generator[psycopg.Connection]:
    """Run one transaction that can only see and change this organization's rows.

    In a snapshot, every query sees the same moment. Otherwise each one sees the newest rows.
    """
    with pool.connection() as connection:
        if is_snapshot:
            # Postgres accepts this only before the transaction's first query.
            connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        set_organization(connection, organization_id)
        yield connection


def set_organization(connection: psycopg.Connection, organization_id: UUID) -> None:
    """Let the rest of the transaction see and change this organization's rows."""
    connection.execute("SELECT set_config('app.organization_id', %s, true)", [str(organization_id)])


@contextmanager
def user_transaction(pool: ConnectionPool, user_id: UUID) -> Generator[psycopg.Connection]:
    """Run one transaction that can only see which organization this user belongs to."""
    with pool.connection() as connection:
        connection.execute("SELECT set_config('app.user_id', %s, true)", [str(user_id)])
        yield connection


def is_database_reachable(database_url: str) -> bool:
    try:
        with psycopg.connect(
            database_url,
            connect_timeout=_CONNECT_TIMEOUT_SECONDS,
            # The server enforces the first limit. The second covers a lost network, on Linux.
            options=f"-c statement_timeout={_QUERY_TIMEOUT_MS}",
            tcp_user_timeout=_QUERY_TIMEOUT_MS,
        ) as connection:
            connection.execute("SELECT 1")
    except psycopg.OperationalError as error:
        # The driver's message can include the host and user, so log only the type.
        _logger.warning("database_unreachable", error_type=type(error).__name__)
        return False
    return True
