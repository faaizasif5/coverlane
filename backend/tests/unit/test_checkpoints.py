from dataclasses import dataclass

from psycopg_pool import ConnectionPool

from coverlane.infrastructure.checkpoints import create_checkpointer


@dataclass
class NotAllowed:
    value: str


def test_a_checkpoint_cannot_create_python_objects() -> None:
    serializer = create_checkpointer(ConnectionPool(open=False)).serde

    loaded = serializer.loads_typed(serializer.dumps_typed(NotAllowed("x")))

    assert not isinstance(loaded, NotAllowed)
