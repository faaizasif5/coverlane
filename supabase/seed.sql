-- Local development only. Hosted passwords are set by hand and never committed.
alter role coverlane_api password 'local-api';
alter role coverlane_worker password 'local-worker';
