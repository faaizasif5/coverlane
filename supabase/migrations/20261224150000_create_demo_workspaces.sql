-- Only a demo has an end. Access stops then, and app.delete_ended_demos deletes it later (ADR 19).
alter table app.organizations add column ends_at timestamptz;
create index on app.organizations (ends_at) where ends_at is not null;

-- A sample is part of the app, so it has no file in storage.
alter table app.certificates alter column storage_path drop not null;
alter table app.certificates add column sample text;
alter table app.certificates add constraint certificates_file_or_sample
  check (num_nonnulls(storage_path, sample) = 1);

alter table app.email_drafts drop constraint email_drafts_written_by_check;
alter table app.email_drafts add constraint email_drafts_written_by_check
  check (written_by in ('llm', 'saved', 'standard', 'person'));

-- Gives the transaction's user a demo, and returns its vendor. The names are those on the sample
-- certificates. Fails if the user already has an organization, and then nothing is saved.
create function app.create_demo_workspace() returns uuid
language plpgsql security definer
set search_path = ''
as $$
declare
  new_vendor_id uuid;
begin
  -- One at a time, so that two cannot both take the last place.
  perform pg_advisory_xact_lock(hashtext('app.create_demo_workspace'));
  if (select count(*) from app.organizations where ends_at is not null) >= 200 then
    raise exception 'too many demos' using errcode = 'configuration_limit_exceeded';
  end if;
  perform app.create_workspace('Sample General Contractors Inc.');
  update app.organizations set ends_at = created_at + interval '24 hours'
    where id = (
      select organization_id from app.organization_members where user_id = app.current_user_id()
    );
  insert into app.vendors (organization_id, name, contact_email)
    select organization_id, 'Northwind Example Roofing LLC', 'office@example.com'
    from app.organization_members where user_id = app.current_user_id()
    returning id into new_vendor_id;
  return new_vendor_id;
end
$$;

revoke execute on function app.create_demo_workspace() from public;
grant execute on function app.create_demo_workspace() to coverlane_api;

-- Deletes demos that ended over an hour ago, and returns how many. A few at a time, to stay within
-- the worker's time limit. It takes no arguments, so a mistake in our code cannot make it delete
-- anything else.
create function app.delete_ended_demos() returns integer
language plpgsql security definer
set search_path = ''
as $$
declare
  ended uuid[];
  tenant_table text;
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
    delete from langgraph.checkpoint_writes where thread_id in
      (select id::text from app.check_runs where organization_id = any (ended));
    delete from langgraph.checkpoint_blobs where thread_id in
      (select id::text from app.check_runs where organization_id = any (ended));
    delete from langgraph.checkpoints where thread_id in
      (select id::text from app.check_runs where organization_id = any (ended));
    -- Rows that point at others come first. A new table must be added here, or its rows stop the
    -- whole deletion.
    foreach tenant_table in array array[
      'jobs', 'audit_events', 'inbox_messages', 'outbox_emails', 'approvals', 'email_drafts',
      'findings', 'field_confirmations', 'extracted_fields', 'check_runs', 'certificates',
      'vendors', 'requirement_sets', 'organization_members'
    ] loop
      execute format('delete from app.%I where organization_id = any ($1)', tenant_table)
        using ended;
    end loop;
    delete from app.organizations where id = any (ended);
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

revoke execute on function app.delete_ended_demos() from public;
grant execute on function app.delete_ended_demos() to coverlane_worker;
