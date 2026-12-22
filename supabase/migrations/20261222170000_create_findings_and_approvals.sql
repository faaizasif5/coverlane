alter table app.check_runs drop constraint check_runs_status_check;
alter table app.check_runs add constraint check_runs_status_check
  check (status in ('queued', 'awaiting_approval', 'completed', 'failed'));

create table app.findings (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references app.organizations,
  check_run_id uuid not null,
  rule text not null,
  outcome text not null check (outcome in ('pass', 'issue', 'needs_review')),
  reason text not null,
  created_at timestamptz not null default now(),
  unique (organization_id, check_run_id, rule),
  foreign key (organization_id, check_run_id) references app.check_runs (organization_id, id)
);

-- A new version is a new row, so an approval always points at the exact text a person saw.
create table app.email_drafts (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references app.organizations,
  check_run_id uuid not null,
  version integer not null check (version > 0),
  subject text not null,
  body text not null,
  created_at timestamptz not null default now(),
  unique (organization_id, check_run_id, version),
  unique (organization_id, check_run_id, id),
  foreign key (organization_id, check_run_id) references app.check_runs (organization_id, id)
);

create table app.approvals (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references app.organizations,
  check_run_id uuid not null,
  email_draft_id uuid not null,
  decision text not null check (decision in ('approved', 'rejected')),
  decided_by text not null,
  created_at timestamptz not null default now(),
  unique (organization_id, check_run_id),
  -- Includes the run, so an approval cannot point at another run's draft.
  foreign key (organization_id, check_run_id, email_draft_id)
    references app.email_drafts (organization_id, check_run_id, id)
);


alter table app.findings enable row level security;
alter table app.findings force row level security;
create policy current_organization on app.findings to coverlane_api, coverlane_worker
  using (organization_id = (select app.current_organization_id()));

alter table app.email_drafts enable row level security;
alter table app.email_drafts force row level security;
create policy current_organization on app.email_drafts to coverlane_api, coverlane_worker
  using (organization_id = (select app.current_organization_id()));

alter table app.approvals enable row level security;
alter table app.approvals force row level security;
create policy current_organization on app.approvals to coverlane_api, coverlane_worker
  using (organization_id = (select app.current_organization_id()));


grant select on app.findings, app.email_drafts to coverlane_api;
grant select, insert on app.findings, app.email_drafts to coverlane_worker;

grant insert on app.approvals to coverlane_api;
grant select on app.approvals to coverlane_worker;

-- A decision puts a paused run back in the queue.
grant update (status) on app.check_runs to coverlane_api;
