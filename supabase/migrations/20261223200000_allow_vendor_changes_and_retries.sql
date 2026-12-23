-- People add vendors and correct their details.
grant insert, update (name, contact_email) on app.vendors to coverlane_api;

-- Trying a failed check again puts its run back in the queue, which clears the reason.
grant update (failure_reason) on app.check_runs to coverlane_api;
