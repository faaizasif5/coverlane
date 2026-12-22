-- The address is part of what a person approves, so it is fixed when the draft is written.
alter table app.email_drafts add column recipient text;
update app.email_drafts as draft set recipient = vendor.contact_email
  from app.check_runs as run
  join app.certificates as certificate on certificate.id = run.certificate_id
  join app.vendors as vendor on vendor.id = certificate.vendor_id
  where run.id = draft.check_run_id;
alter table app.email_drafts alter column recipient set not null;

-- A corrected certificate points at the one it replaces, and its run at the earlier run.
alter table app.certificates add column supersedes_id uuid;
alter table app.certificates add foreign key (organization_id, supersedes_id)
  references app.certificates (organization_id, id);
create index on app.certificates (organization_id, supersedes_id);

alter table app.check_runs add column previous_run_id uuid;
alter table app.check_runs add foreign key (organization_id, previous_run_id)
  references app.check_runs (organization_id, id);
create index on app.check_runs (organization_id, previous_run_id);

alter table app.approvals add unique (organization_id, id);

-- An approved email that must be sent. The text is in the approved draft, which never changes.
create table app.outbox_emails (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references app.organizations,
  approval_id uuid not null,
  idempotency_key text not null unique,
  status text not null default 'pending' check (status in ('pending', 'sent')),
  provider_message_id text,
  sent_at timestamptz,
  created_at timestamptz not null default now(),
  unique (organization_id, approval_id),
  foreign key (organization_id, approval_id) references app.approvals (organization_id, id),
  check (num_nonnulls(provider_message_id, sent_at) = case when status = 'sent' then 2 else 0 end)
);

-- The fake email provider's own store. It has no reference to our other tables, because a real
-- provider would know nothing about them. The key is what stops a repeated send.
create table app.inbox_messages (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references app.organizations,
  idempotency_key text not null,
  recipient text not null,
  subject text not null,
  body text not null,
  received_at timestamptz not null default now(),
  unique (organization_id, idempotency_key)
);


alter table app.outbox_emails enable row level security;
alter table app.outbox_emails force row level security;
create policy current_organization on app.outbox_emails to coverlane_api, coverlane_worker
  using (organization_id = (select app.current_organization_id()));

alter table app.inbox_messages enable row level security;
alter table app.inbox_messages force row level security;
create policy current_organization on app.inbox_messages to coverlane_api, coverlane_worker
  using (organization_id = (select app.current_organization_id()));

grant select on app.outbox_emails, app.inbox_messages to coverlane_api;
grant select, insert, update (status, provider_message_id, sent_at)
  on app.outbox_emails to coverlane_worker;
grant select, insert on app.inbox_messages to coverlane_worker;

-- The worker looks up the vendor's address through the run's certificate.
alter policy current_organization on app.vendors to coverlane_api, coverlane_worker;
alter policy current_organization on app.certificates to coverlane_api, coverlane_worker;
grant select on app.vendors, app.certificates to coverlane_worker;
