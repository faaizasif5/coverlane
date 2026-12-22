import psycopg
import structlog

_CONNECT_TIMEOUT_SECONDS = 2
_QUERY_TIMEOUT_MS = 2_000

_logger = structlog.get_logger(__name__)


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
