-- A sample's run can be broken once, on purpose (ADR 20).
alter table app.check_runs
  add column fault text
    check (fault in ('pdf_timeout', 'damaged_reply', 'worker_crash', 'lost_email_reply')),
  add column fault_happened_at timestamptz,
  add constraint check_runs_fault_happened check (fault is not null or fault_happened_at is null);

grant update (fault_happened_at) on app.check_runs to coverlane_worker;
