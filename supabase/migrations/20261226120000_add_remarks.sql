-- The remarks whose dates or amounts nothing explains, with their places, and the fields that wait
-- only for a person to say that they are about something else (ADR 32). Null if there are none.
alter table app.check_runs
  add column remarks jsonb check (jsonb_typeof(remarks) = 'object');

grant update (remarks) on app.check_runs to coverlane_worker;
