"""Every table must be protected, and each role may do only what is listed here."""

import psycopg
import pytest

API = "coverlane_api"
WORKER = "coverlane_worker"

TABLE_GRANTS = {
    (API, "organizations", "SELECT"),
    (API, "organization_members", "SELECT"),
    (API, "vendors", "SELECT"),
    (API, "vendors", "INSERT"),
    (API, "requirement_sets", "SELECT"),
    (API, "requirement_sets", "INSERT"),
    (API, "certificates", "SELECT"),
    (API, "certificates", "INSERT"),
    (API, "check_runs", "SELECT"),
    (API, "check_runs", "INSERT"),
    (API, "extracted_fields", "SELECT"),
    (API, "field_confirmations", "SELECT"),
    (API, "field_confirmations", "INSERT"),
    (API, "findings", "SELECT"),
    (API, "email_drafts", "SELECT"),
    (API, "email_drafts", "INSERT"),
    (API, "approvals", "SELECT"),
    (API, "approvals", "INSERT"),
    (API, "outbox_emails", "SELECT"),
    (API, "inbox_messages", "SELECT"),
    (API, "audit_events", "SELECT"),
    (API, "audit_events", "INSERT"),
    (API, "jobs", "INSERT"),
    (API, "deleted_checks", "SELECT"),
    (WORKER, "organizations", "SELECT"),
    (WORKER, "vendors", "SELECT"),
    (WORKER, "requirement_sets", "SELECT"),
    (WORKER, "certificates", "SELECT"),
    (WORKER, "check_runs", "SELECT"),
    (WORKER, "extracted_fields", "SELECT"),
    (WORKER, "extracted_fields", "INSERT"),
    (WORKER, "field_confirmations", "SELECT"),
    (WORKER, "findings", "SELECT"),
    (WORKER, "findings", "INSERT"),
    (WORKER, "email_drafts", "SELECT"),
    (WORKER, "email_drafts", "INSERT"),
    (WORKER, "approvals", "SELECT"),
    (WORKER, "outbox_emails", "SELECT"),
    (WORKER, "outbox_emails", "INSERT"),
    (WORKER, "inbox_messages", "SELECT"),
    (WORKER, "inbox_messages", "INSERT"),
    (WORKER, "jobs", "SELECT"),
    (WORKER, "audit_events", "INSERT"),
}
UPDATABLE_COLUMNS = {
    (API, "organizations", "name"),
    (API, "vendors", "name"),
    (API, "vendors", "contact_email"),
    (API, "check_runs", "status"),
    (API, "check_runs", "failure_reason"),
    (WORKER, "check_runs", "status"),
    (WORKER, "check_runs", "failure_reason"),
    (WORKER, "check_runs", "fault_happened_at"),
    (WORKER, "check_runs", "remarks"),
    (WORKER, "outbox_emails", "status"),
    (WORKER, "outbox_emails", "provider_message_id"),
    (WORKER, "outbox_emails", "sent_at"),
    (WORKER, "jobs", "status"),
    (WORKER, "jobs", "attempts"),
    (WORKER, "jobs", "available_at"),
    (WORKER, "jobs", "lease_owner"),
    (WORKER, "jobs", "lease_token"),
    (WORKER, "jobs", "lease_expires_at"),
}


def test_every_table_enforces_row_level_security(admin: psycopg.Connection) -> None:
    unprotected = admin.execute(
        """
        SELECT relname FROM pg_class
        WHERE relnamespace = 'app'::regnamespace AND relkind IN ('r', 'p')
          AND NOT (relrowsecurity AND relforcerowsecurity)
        """
    ).fetchall()

    assert unprotected == []


def test_every_table_belongs_to_an_organization(admin: psycopg.Connection) -> None:
    without_organization = admin.execute(
        """
        SELECT relname FROM pg_class
        WHERE relnamespace = 'app'::regnamespace AND relkind IN ('r', 'p')
          AND NOT EXISTS (
            SELECT FROM pg_attribute
            WHERE attrelid = pg_class.oid AND attname = 'organization_id' AND attnotnull
          )
        """
    ).fetchall()

    assert without_organization == [("organizations",)]


def test_references_between_tenant_tables_include_the_organization(
    admin: psycopg.Connection,
) -> None:
    single_column_references = admin.execute(
        """
        SELECT conrelid::regclass::text, conname FROM pg_constraint
        WHERE contype = 'f' AND connamespace = 'app'::regnamespace
          AND confrelid <> 'app.organizations'::regclass AND cardinality(conkey) < 2
        """
    ).fetchall()

    assert single_column_references == []


def test_roles_have_only_the_listed_table_grants(admin: psycopg.Connection) -> None:
    grants = admin.execute(
        """
        SELECT grantee, table_name, privilege_type FROM information_schema.role_table_grants
        WHERE table_schema = 'app' AND grantee <> 'postgres'
        """
    ).fetchall()

    assert set(grants) == TABLE_GRANTS


def test_roles_can_update_only_the_listed_columns(admin: psycopg.Connection) -> None:
    columns = admin.execute(
        """
        SELECT grantee, table_name, column_name FROM information_schema.column_privileges
        WHERE table_schema = 'app' AND grantee <> 'postgres' AND privilege_type = 'UPDATE'
        """
    ).fetchall()

    assert set(columns) == UPDATABLE_COLUMNS


@pytest.mark.parametrize("role", [API, WORKER])
def test_roles_cannot_bypass_row_level_security(admin: psycopg.Connection, role: str) -> None:
    attributes = admin.execute(
        """
        SELECT rolsuper, rolbypassrls, rolcreaterole, rolcreatedb,
               EXISTS (SELECT FROM pg_auth_members WHERE member = pg_roles.oid)
        FROM pg_roles WHERE rolname = %s
        """,
        [role],
    ).fetchone()

    assert attributes == (False, False, False, False, False)


@pytest.mark.parametrize("role", ["anon", "authenticated", "service_role"])
def test_supabase_api_roles_cannot_reach_the_schema(admin: psycopg.Connection, role: str) -> None:
    allowed = admin.execute("SELECT has_schema_privilege(%s, 'app', 'USAGE')", [role]).fetchone()

    assert allowed == (False,)
