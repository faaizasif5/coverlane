from uuid import UUID

from psycopg_pool import ConnectionPool

from coverlane.application.email import OutgoingEmail
from coverlane.infrastructure.database import organization_transaction


class FakeInbox:
    """An email provider that delivers to a table in the app.

    It saves in its own transaction, as a real provider would, so a crash can fall between
    sending an email and recording that it was sent.
    """

    def __init__(self, pool: ConnectionPool, organization_id: UUID) -> None:
        self._pool = pool
        self._organization_id = organization_id

    def send(self, email: OutgoingEmail) -> str:
        with organization_transaction(self._pool, self._organization_id) as connection:
            connection.execute(
                """
                INSERT INTO app.inbox_messages
                  (organization_id, idempotency_key, recipient, subject, body)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (organization_id, idempotency_key) DO NOTHING
                """,
                [
                    self._organization_id,
                    email.idempotency_key,
                    email.recipient,
                    email.subject,
                    email.body,
                ],
            )
            message = connection.execute(
                """
                SELECT id FROM app.inbox_messages
                WHERE organization_id = %s AND idempotency_key = %s
                """,
                [self._organization_id, email.idempotency_key],
            ).fetchone()
        assert message is not None  # noqa: S101 - inserted above or by an earlier send
        return str(message[0])
