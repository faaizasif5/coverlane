-- The review screen shows what was confirmed and decided.
grant select on app.field_confirmations, app.approvals to coverlane_api;

-- A person can change an email while approving it, which saves another version.
grant insert on app.email_drafts to coverlane_api;
alter table app.email_drafts drop constraint email_drafts_written_by_check;
alter table app.email_drafts add constraint email_drafts_written_by_check
  check (written_by in ('llm', 'standard', 'person'));

-- One transaction can record several events, which now() would give the same time.
alter table app.audit_events alter column created_at set default clock_timestamp();
