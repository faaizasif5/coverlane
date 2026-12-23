-- The run page shows the steps of a check. Events stay append-only: neither role can change or
-- delete them.
grant select on app.audit_events to coverlane_api;
