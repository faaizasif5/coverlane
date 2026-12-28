-- People can delete a vendor, or their workspace and account (ADR 35). This file deletes nothing by
-- itself.

-- Today's checks of vendors that were deleted. They still count for the daily limits (ADR 19).
-- It keeps no reference to the vendor or the certificate.
create table app.deleted_checks (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references app.organizations,
  actor text not null,
  was_sample boolean not null,
  started_at timestamptz not null
);
create index on app.deleted_checks (organization_id, actor);

alter table app.deleted_checks enable row level security;
alter table app.deleted_checks force row level security;
create policy current_organization on app.deleted_checks to coverlane_api
  using (organization_id = (select app.current_organization_id()));
grant select on app.deleted_checks to coverlane_api;

-- Deletes organizations with everything they have. Only the functions below may call it, after they
-- made sure that nothing is running.
create function app.delete_organizations(ids uuid[]) returns void
language plpgsql
set search_path = ''
as $$
declare
  tenant_table text;
begin
  delete from langgraph.checkpoint_writes where thread_id in
    (select id::text from app.check_runs where organization_id = any (ids));
  delete from langgraph.checkpoint_blobs where thread_id in
    (select id::text from app.check_runs where organization_id = any (ids));
  delete from langgraph.checkpoints where thread_id in
    (select id::text from app.check_runs where organization_id = any (ids));
  -- Rows that point at others come first. A new table must be added here, or its rows stop the
  -- whole deletion. If it has a vendor's data, app.delete_vendor needs it too.
  foreach tenant_table in array array[
    'jobs', 'audit_events', 'inbox_messages', 'outbox_emails', 'approvals', 'email_drafts',
    'findings', 'field_confirmations', 'extracted_fields', 'check_runs', 'certificates',
    'vendors', 'requirement_sets', 'deleted_checks', 'organization_members'
  ] loop
    execute format('delete from app.%I where organization_id = any ($1)', tenant_table) using ids;
  end loop;
  delete from app.organizations where id = any (ids);
end
$$;
revoke execute on function app.delete_organizations(uuid[]) from public;

-- As before, but with the shared list of tables.
create or replace function app.delete_ended_demos() returns integer
language plpgsql security definer
set search_path = ''
as $$
declare
  ended uuid[];
begin
  select array_agg(id) into ended from (
    select id from app.organizations as organization
    where ends_at < now() - interval '1 hour' and not exists (
      select from app.jobs
      where organization_id = organization.id
        and status = 'running' and lease_expires_at > now()
    )
    order by ends_at limit 20
    for update skip locked
  ) as demo;

  if ended is not null then
    -- Another worker may have started one of their checks just now. After this, none can.
    perform from app.jobs where organization_id = any (ended) for update;
    select array_agg(demo_id) into ended from unnest(ended) as demo_id where not exists (
      select from app.jobs
      where organization_id = demo_id and status = 'running' and lease_expires_at > now()
    );
  end if;

  if ended is not null then
    perform app.delete_organizations(ended);
  end if;

  -- Databases built only from these migrations do not have Supabase's table.
  if to_regclass('auth.users') is not null then
    execute $sql$
      delete from auth.users as account
      where is_anonymous and created_at < now() - interval '25 hours' and not exists (
        select from app.organization_members where user_id = account.id
      )
    $sql$;
  end if;
  return coalesce(cardinality(ended), 0);
end
$$;

-- Deletes a vendor of the current organization with its checks, or returns the files that must be
-- deleted from storage first. The caller deletes them, names them here, and asks again. Until then
-- the rows stay, so that a file is never forgotten.
create function app.delete_vendor(vendor uuid, deleted_files text[]) returns text[]
language plpgsql security definer
set search_path = ''
as $$
declare
  organization uuid := app.current_organization_id();
  runs uuid[];
  files text[];
begin
  -- Rows are locked in the order in which a worker locks them. The vendor's lock stops new
  -- certificates, and the locks on its runs stop new jobs.
  perform from app.jobs as job
    join app.check_runs as run on run.id = job.check_run_id
    join app.certificates as certificate on certificate.id = run.certificate_id
    where certificate.organization_id = organization and certificate.vendor_id = vendor
    for update of job;
  perform from app.vendors where organization_id = organization and id = vendor for update;
  if not found then
    raise exception 'no such vendor' using errcode = 'no_data_found';
  end if;
  perform from app.check_runs as run
    join app.certificates as certificate on certificate.id = run.certificate_id
    where certificate.organization_id = organization and certificate.vendor_id = vendor
    for update of run;
  select coalesce(array_agg(run.id), '{}') into runs from app.check_runs as run
    join app.certificates as certificate on certificate.id = run.certificate_id
    where certificate.organization_id = organization and certificate.vendor_id = vendor;
  perform from app.jobs
    where organization_id = organization and check_run_id = any (runs) for update;
  -- Its worker would save progress for a check that no longer exists.
  if exists (
    select from app.jobs
    where organization_id = organization and check_run_id = any (runs)
      and status = 'running' and lease_expires_at > now()
  ) then
    raise exception 'a check is running' using errcode = 'object_in_use';
  end if;

  select array_agg(storage_path) into files from app.certificates
    where organization_id = organization and vendor_id = vendor
      and storage_path is not null and storage_path <> all (deleted_files);
  if files is not null then
    -- No worker may start a check while its file is being deleted. If the deletion is given up,
    -- the check goes on after this.
    update app.jobs set status = 'queued', available_at = now() + interval '2 minutes',
        lease_owner = null, lease_token = null, lease_expires_at = null
      where organization_id = organization and check_run_id = any (runs) and status in ('queued', 'running');
    return files;
  end if;

  delete from app.deleted_checks
    where organization_id = organization and started_at < date_trunc('day', now(), 'UTC');
  insert into app.deleted_checks (organization_id, actor, was_sample, started_at)
    select organization, event.actor, certificate.sample is not null, event.created_at
    from app.audit_events as event
    join app.check_runs as run on run.id = event.check_run_id
    join app.certificates as certificate on certificate.id = run.certificate_id
    where event.organization_id = organization and event.check_run_id = any (runs)
      and event.action = 'check_started'
      and event.created_at >= date_trunc('day', now(), 'UTC');

  delete from langgraph.checkpoint_writes where thread_id = any (runs::text[]);
  delete from langgraph.checkpoint_blobs where thread_id = any (runs::text[]);
  delete from langgraph.checkpoints where thread_id = any (runs::text[]);
  delete from app.jobs where organization_id = organization and check_run_id = any (runs);
  delete from app.audit_events where organization_id = organization and check_run_id = any (runs);
  delete from app.inbox_messages where organization_id = organization and idempotency_key in (
    select email.idempotency_key from app.outbox_emails as email
    join app.approvals as approval on approval.id = email.approval_id
    where approval.organization_id = organization and approval.check_run_id = any (runs)
  );
  delete from app.outbox_emails where organization_id = organization and approval_id in
    (select id from app.approvals
     where organization_id = organization and check_run_id = any (runs));
  delete from app.approvals where organization_id = organization and check_run_id = any (runs);
  delete from app.email_drafts where organization_id = organization and check_run_id = any (runs);
  delete from app.findings where organization_id = organization and check_run_id = any (runs);
  delete from app.field_confirmations
    where organization_id = organization and check_run_id = any (runs);
  delete from app.extracted_fields
    where organization_id = organization and check_run_id = any (runs);
  delete from app.check_runs where organization_id = organization and id = any (runs);
  delete from app.certificates where organization_id = organization and vendor_id = vendor;
  delete from app.vendors where organization_id = organization and id = vendor;
  return '{}';
end
$$;
revoke execute on function app.delete_vendor(uuid, text[]) from public;
grant execute on function app.delete_vendor(uuid, text[]) to coverlane_api;

-- Only for app.delete_workspace.
create function app.delete_account(account uuid) returns void
language plpgsql
set search_path = ''
as $$
begin
  -- Databases built only from these migrations do not have Supabase's table.
  if to_regclass('auth.users') is not null then
    execute 'delete from auth.users where id = $1' using account;
  end if;
end
$$;
revoke execute on function app.delete_account(uuid) from public;

-- Deletes the workspace of the transaction's user and their account, in the same two steps as
-- app.delete_vendor. It finds the workspace itself, so our code cannot name a wrong one.
create function app.delete_workspace(deleted_files text[]) returns text[]
language plpgsql security definer
set search_path = ''
as $$
declare
  account uuid := app.current_user_id();
  workspace uuid;
  files text[];
begin
  if account is null then
    raise exception 'no user is set' using errcode = 'no_data_found';
  end if;
  select organization_id into workspace from app.organization_members where user_id = account;
  if workspace is null then
    -- Already deleted, but the answer got lost.
    perform app.delete_account(account);
    return '{}';
  end if;
  perform from app.jobs where organization_id = workspace for update;
  -- Every new row of an organization needs a lock on it, so nothing can be added after this. A demo
  -- is deleted by app.delete_ended_demos.
  perform from app.organizations where id = workspace and ends_at is null for update;
  if not found then
    raise exception 'no workspace' using errcode = 'no_data_found';
  end if;
  perform from app.jobs where organization_id = workspace for update;
  if exists (
    select from app.jobs
    where organization_id = workspace and status = 'running' and lease_expires_at > now()
  ) then
    raise exception 'a check is running' using errcode = 'object_in_use';
  end if;

  select array_agg(storage_path) into files from app.certificates
    where organization_id = workspace
      and storage_path is not null and storage_path <> all (deleted_files);
  if files is not null then
    -- No worker may start a check while its file is being deleted. If the deletion is given up,
    -- the check goes on after this.
    update app.jobs set status = 'queued', available_at = now() + interval '2 minutes',
        lease_owner = null, lease_token = null, lease_expires_at = null
      where organization_id = workspace and status in ('queued', 'running');
    return files;
  end if;

  perform app.delete_organizations(array[workspace]);
  perform app.delete_account(account);
  return '{}';
end
$$;
revoke execute on function app.delete_workspace(text[]) from public;
grant execute on function app.delete_workspace(text[]) to coverlane_api;
