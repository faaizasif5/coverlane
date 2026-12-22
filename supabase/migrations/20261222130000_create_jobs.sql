create table app.jobs (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references app.organizations,
  check_run_id uuid not null,
  status text not null default 'queued'
    check (status in ('queued', 'running', 'completed', 'failed')),
  attempts integer not null default 0,
  available_at timestamptz not null default now(),
  lease_owner text,
  lease_token uuid,
  lease_expires_at timestamptz,
  created_at timestamptz not null default now(),
  foreign key (organization_id, check_run_id) references app.check_runs (organization_id, id),
  -- A job has a complete lease while it runs, and none otherwise.
  check (num_nonnulls(lease_owner, lease_token, lease_expires_at)
         = case when status = 'running' then 3 else 0 end)
);
create index on app.jobs (organization_id, check_run_id);
create index on app.jobs (available_at) where status in ('queued', 'running');
create unique index one_active_job_per_run on app.jobs (check_run_id)
  where status in ('queued', 'running');

alter table app.jobs enable row level security;
alter table app.jobs force row level security;

create policy current_organization on app.jobs to coverlane_api, coverlane_worker
  using (organization_id = (select app.current_organization_id()));

-- The worker cannot know the organization until it has claimed a job, so it sees every job while
-- no organization is set. Jobs hold only IDs and queue state. In that state it can only start
-- unfinished jobs: finishing one needs the organization.
create policy read_to_claim on app.jobs for select to coverlane_worker
  using ((select app.current_organization_id()) is null);
create policy claim on app.jobs for update to coverlane_worker
  using ((select app.current_organization_id()) is null and status in ('queued', 'running'))
  with check ((select app.current_organization_id()) is null and status = 'running');

grant insert on app.jobs to coverlane_api;
grant select on app.jobs to coverlane_worker;
grant update (status, attempts, available_at, lease_owner, lease_token, lease_expires_at)
  on app.jobs to coverlane_worker;
