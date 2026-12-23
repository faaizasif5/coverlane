-- What an organization asks of its vendors. A change is a new version, so a check can always show
-- what it was judged by. Limits are minimums in dollars.
create table app.requirement_sets (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references app.organizations,
  version integer not null check (version > 0),
  general_liability_each_occurrence bigint not null check (general_liability_each_occurrence >= 0),
  general_liability_aggregate bigint not null check (general_liability_aggregate >= 0),
  auto_liability bigint not null check (auto_liability >= 0),
  additional_insured boolean not null,
  created_at timestamptz not null default now(),
  unique (organization_id, version),
  unique (organization_id, id)
);

-- Sample settings, not advice.
insert into app.requirement_sets
  (organization_id, version, general_liability_each_occurrence, general_liability_aggregate,
   auto_liability, additional_insured)
  select id, 1, 1000000, 2000000, 1000000, true from app.organizations;

alter table app.check_runs add column requirement_set_id uuid;
update app.check_runs as run set requirement_set_id = requirements.id
  from app.requirement_sets as requirements
  where requirements.organization_id = run.organization_id;
alter table app.check_runs alter column requirement_set_id set not null;
alter table app.check_runs add foreign key (organization_id, requirement_set_id)
  references app.requirement_sets (organization_id, id);
create index on app.check_runs (organization_id, requirement_set_id);

-- The fields a rule looked at. Until now there was one rule.
alter table app.findings add column fields text[];
update app.findings
  set fields = array['general_liability_effective_date', 'general_liability_expiry_date'];
alter table app.findings alter column fields set not null;
alter table app.findings add check (cardinality(fields) > 0);

-- Rules see only confirmed fields, so nothing is left for a person to review.
update app.findings set outcome = 'issue' where outcome = 'needs_review';
alter table app.findings drop constraint findings_outcome_check;
alter table app.findings add constraint findings_outcome_check
  check (outcome in ('pass', 'issue'));


alter table app.requirement_sets enable row level security;
alter table app.requirement_sets force row level security;
create policy current_organization on app.requirement_sets to coverlane_api, coverlane_worker
  using (organization_id = (select app.current_organization_id()));

grant select on app.requirement_sets to coverlane_api, coverlane_worker;

-- The worker compares the certificate holder with the organization's name.
alter policy current_organization on app.organizations to coverlane_api, coverlane_worker;
grant select on app.organizations to coverlane_worker;
