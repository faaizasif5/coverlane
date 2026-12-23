"""What an organization asks of its vendors. Each change is a new version (ADR 12)."""

from dataclasses import dataclass
from uuid import UUID

import psycopg

from coverlane.domain.rules import Requirements


class RequirementsNotFoundError(Exception):
    """This organization has no requirements to check a certificate against."""


class RequirementsChangedError(Exception):
    """Someone saved newer requirements than the ones this change is based on."""


@dataclass(frozen=True)
class RequirementsVersion:
    version: int
    requirements: Requirements


def current_requirements(
    connection: psycopg.Connection, organization_id: UUID
) -> RequirementsVersion:
    row = connection.execute(
        """
        SELECT version, general_liability_each_occurrence, general_liability_aggregate,
               auto_liability, additional_insured
        FROM app.requirement_sets WHERE organization_id = %s ORDER BY version DESC LIMIT 1
        """,
        [organization_id],
    ).fetchone()
    if row is None:
        raise RequirementsNotFoundError
    version, *requirements = row
    return RequirementsVersion(version, Requirements(*requirements))


def change_requirements(
    connection: psycopg.Connection,
    organization_id: UUID,
    requirements: Requirements,
    *,
    based_on_version: int,
) -> RequirementsVersion:
    """Save a new version, unless nothing changed. Checks that already started keep theirs."""
    current = current_requirements(connection, organization_id)
    if current.version != based_on_version:
        raise RequirementsChangedError
    if current.requirements == requirements:
        return current

    changed = RequirementsVersion(current.version + 1, requirements)
    saved = connection.execute(
        """
        INSERT INTO app.requirement_sets
          (organization_id, version, general_liability_each_occurrence,
           general_liability_aggregate, auto_liability, additional_insured)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (organization_id, version) DO NOTHING
        """,
        [
            organization_id,
            changed.version,
            requirements.general_liability_each_occurrence,
            requirements.general_liability_aggregate,
            requirements.auto_liability,
            requirements.additional_insured,
        ],
    )
    if saved.rowcount == 0:
        # Another change was saved since the first query.
        raise RequirementsChangedError
    return changed
