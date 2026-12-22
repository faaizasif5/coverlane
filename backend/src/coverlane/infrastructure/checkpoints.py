from typing import cast

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from psycopg import Connection
from psycopg.rows import DictRow
from psycopg_pool import ConnectionPool


def create_checkpointer(pool: ConnectionPool) -> PostgresSaver:
    """Save workflow progress through the worker's pool."""
    return PostgresSaver(
        # Its type asks for dictionary rows, but it sets the row format itself on every query.
        cast(ConnectionPool[Connection[DictRow]], pool),
        # Otherwise LangGraph would load any Python type that a checkpoint names.
        serde=JsonPlusSerializer(allowed_msgpack_modules=None),
    )
