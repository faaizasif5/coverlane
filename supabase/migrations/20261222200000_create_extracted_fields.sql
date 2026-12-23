alter table app.check_runs drop constraint check_runs_status_check;
alter table app.check_runs add constraint check_runs_status_check check (
  status in ('queued', 'awaiting_confirmation', 'awaiting_approval', 'completed', 'failed')
);

-- A fixed code such as 'scanned', never an error message, which could contain customer data.
-- Null for unexpected errors.
alter table app.check_runs add column failure_reason text
  check (failure_reason is null or (failure_reason ~ '^[a-z_]+$' and status = 'failed'));

-- What the LLM reported and our code checked. Never changed, so a person's corrections stay visible.
create table app.extracted_fields (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references app.organizations,
  check_run_id uuid not null,
  name text not null,
  status text not null check (status in ('found', 'missing', 'unclear')),
  value text,
  quote text,
  page integer,
  box_left double precision,
  box_top double precision,
  box_right double precision,
  box_bottom double precision,
  created_at timestamptz not null default now(),
  unique (organization_id, check_run_id, name),
  foreign key (organization_id, check_run_id) references app.check_runs (organization_id, id),
  -- Only a found field has a value, and it always has its evidence.
  check (num_nonnulls(value, quote, page, box_left, box_top, box_right, box_bottom)
         = case when status = 'found' then 7 else 0 end)
);

-- The exact values a person confirmed. Rules use only these.
create table app.field_confirmations (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references app.organizations,
  check_run_id uuid not null,
  field_values jsonb not null check (jsonb_typeof(field_values) = 'object'),
  confirmed_by text not null,
  created_at timestamptz not null default now(),
  unique (organization_id, check_run_id),
  foreign key (organization_id, check_run_id) references app.check_runs (organization_id, id)
);


alter table app.extracted_fields enable row level security;
alter table app.extracted_fields force row level security;
create policy current_organization on app.extracted_fields to coverlane_api, coverlane_worker
  using (organization_id = (select app.current_organization_id()));

alter table app.field_confirmations enable row level security;
alter table app.field_confirmations force row level security;
create policy current_organization on app.field_confirmations to coverlane_api, coverlane_worker
  using (organization_id = (select app.current_organization_id()));


grant select on app.extracted_fields to coverlane_api;
grant select, insert on app.extracted_fields to coverlane_worker;

grant insert on app.field_confirmations to coverlane_api;
grant select on app.field_confirmations to coverlane_worker;

grant update (failure_reason) on app.check_runs to coverlane_worker;
