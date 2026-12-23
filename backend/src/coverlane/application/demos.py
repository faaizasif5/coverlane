"""Workspaces for guests, which end by themselves. See docs/adr/0019-guest-demo-and-limits.md."""

from uuid import UUID

import psycopg

from coverlane.application.members import AlreadyHasOrganizationError


class DemoFullError(Exception):
    """As many demos exist as are allowed at once."""


def create_demo(connection: psycopg.Connection) -> UUID:
    """Create a demo for the transaction's user, and return its vendor."""
    try:
        [(vendor_id,)] = connection.execute("SELECT app.create_demo_workspace()").fetchall()
    except psycopg.errors.UniqueViolation:
        raise AlreadyHasOrganizationError from None
    except psycopg.errors.ConfigurationLimitExceeded:
        raise DemoFullError from None
    return vendor_id


def delete_ended_demos(connection: psycopg.Connection) -> int:
    """Delete some of the demos that ended over an hour ago, and return how many."""
    [(deleted,)] = connection.execute("SELECT app.delete_ended_demos()").fetchall()
    return deleted
