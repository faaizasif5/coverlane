-- A private schema: Supabase grants its public roles access to new tables in "public".
create schema app;

-- Roles belong to the whole server, so they may already exist. Passwords are set outside
-- migrations: locally by seed.sql, and by hand when deploying.
do $$
begin
  if not exists (select from pg_roles where rolname = 'coverlane_api') then
    create role coverlane_api login;
  end if;
  if not exists (select from pg_roles where rolname = 'coverlane_worker') then
    create role coverlane_worker login;
  end if;
end
$$;

-- A stuck process must not hold a lock forever.
alter role coverlane_api set statement_timeout = '10s';
alter role coverlane_api set idle_in_transaction_session_timeout = '15s';
alter role coverlane_worker set statement_timeout = '10s';
alter role coverlane_worker set idle_in_transaction_session_timeout = '15s';

grant usage on schema app to coverlane_api, coverlane_worker;

-- The organization set for this transaction, or null, which matches no rows.
-- After a transaction ends, Postgres leaves the setting as an empty string.
create function app.current_organization_id() returns uuid
language sql stable
set search_path = ''
return nullif(current_setting('app.organization_id', true), '')::uuid;

revoke execute on function app.current_organization_id() from public;
grant execute on function app.current_organization_id() to coverlane_api, coverlane_worker;


create table app.organizations (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  created_at timestamptz not null default now()
);

create table app.vendors (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references app.organizations,
  name text not null,
  contact_email text not null,
  created_at timestamptz not null default now(),
  unique (organization_id, id)
);

create table app.certificates (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references app.organizations,
  vendor_id uuid not null,
  storage_path text not null,
  sha256 text not null check (sha256 ~ '^[0-9a-f]{64}$'),
  created_at timestamptz not null default now(),
  unique (organization_id, id),
  foreign key (organization_id, vendor_id) references app.vendors (organization_id, id)
);
create index on app.certificates (organization_id, vendor_id);

create table app.check_runs (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references app.organizations,
  certificate_id uuid not null,
  status text not null default 'queued' check (status in ('queued', 'completed', 'failed')),
  as_of date not null,
  created_at timestamptz not null default now(),
  unique (organization_id, id),
  foreign key (organization_id, certificate_id) references app.certificates (organization_id, id)
);
create index on app.check_runs (organization_id, certificate_id);

create table app.audit_events (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references app.organizations,
  check_run_id uuid not null,
  actor text not null,
  action text not null,
  created_at timestamptz not null default now(),
  foreign key (organization_id, check_run_id) references app.check_runs (organization_id, id)
);
create index on app.audit_events (organization_id, check_run_id);


alter table app.organizations enable row level security;
alter table app.organizations force row level security;
create policy current_organization on app.organizations to coverlane_api
  using (id = (select app.current_organization_id()));

alter table app.vendors enable row level security;
alter table app.vendors force row level security;
create policy current_organization on app.vendors to coverlane_api
  using (organization_id = (select app.current_organization_id()));

alter table app.certificates enable row level security;
alter table app.certificates force row level security;
create policy current_organization on app.certificates to coverlane_api
  using (organization_id = (select app.current_organization_id()));

alter table app.check_runs enable row level security;
alter table app.check_runs force row level security;
create policy current_organization on app.check_runs to coverlane_api, coverlane_worker
  using (organization_id = (select app.current_organization_id()));

alter table app.audit_events enable row level security;
alter table app.audit_events force row level security;
create policy current_organization on app.audit_events to coverlane_api, coverlane_worker
  using (organization_id = (select app.current_organization_id()));


grant select on app.organizations, app.vendors to coverlane_api;
grant select, insert on app.certificates, app.check_runs to coverlane_api;
grant select, update (status) on app.check_runs to coverlane_worker;

-- Append-only: neither role can read, change or delete events.
grant insert on app.audit_events to coverlane_api, coverlane_worker;
