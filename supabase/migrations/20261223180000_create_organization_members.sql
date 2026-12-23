-- Links a user of Supabase Auth to their organization. There is no foreign key to auth.users,
-- which databases built only from these migrations do not have.
create table app.organization_members (
  user_id uuid primary key,
  organization_id uuid not null references app.organizations,
  created_at timestamptz not null default now()
);
create index on app.organization_members (organization_id);

-- The user set for this transaction, or null, which matches no rows.
create function app.current_user_id() returns uuid
language sql stable
set search_path = ''
return nullif(current_setting('app.user_id', true), '')::uuid;

revoke execute on function app.current_user_id() from public;
grant execute on function app.current_user_id() to coverlane_api;

-- By user, not by organization, because this is how the API finds the organization (ADR 4).
alter table app.organization_members enable row level security;
alter table app.organization_members force row level security;
create policy current_user_only on app.organization_members to coverlane_api
  using (user_id = (select app.current_user_id()));

grant select on app.organization_members to coverlane_api;
