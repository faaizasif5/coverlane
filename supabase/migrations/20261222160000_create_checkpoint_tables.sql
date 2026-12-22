-- Where LangGraph saves a run's progress. The tables match the setup() of
-- langgraph-checkpoint-postgres, and test_checkpoint_tables.py fails if an upgrade changes them.
create schema langgraph;

create table langgraph.checkpoints (
  thread_id text not null,
  checkpoint_ns text not null default '',
  checkpoint_id text not null,
  parent_checkpoint_id text,
  type text,
  checkpoint jsonb not null,
  metadata jsonb not null default '{}',
  primary key (thread_id, checkpoint_ns, checkpoint_id)
);
create index checkpoints_thread_id_idx on langgraph.checkpoints (thread_id);

create table langgraph.checkpoint_blobs (
  thread_id text not null,
  checkpoint_ns text not null default '',
  channel text not null,
  version text not null,
  type text not null,
  blob bytea,
  primary key (thread_id, checkpoint_ns, channel, version)
);
create index checkpoint_blobs_thread_id_idx on langgraph.checkpoint_blobs (thread_id);

create table langgraph.checkpoint_writes (
  thread_id text not null,
  checkpoint_ns text not null default '',
  checkpoint_id text not null,
  task_id text not null,
  idx integer not null,
  channel text not null,
  type text,
  blob bytea not null,
  task_path text not null default '',
  primary key (thread_id, checkpoint_ns, checkpoint_id, task_id, idx)
);
create index checkpoint_writes_thread_id_idx on langgraph.checkpoint_writes (thread_id);

-- These tables have no organization column, so row-level security cannot separate them. Only the
-- worker can reach them, and they hold no customer data. See docs/adr/0004.
grant usage on schema langgraph to coverlane_worker;
grant select, insert, update on all tables in schema langgraph to coverlane_worker;

-- LangGraph does not name a schema in its queries. Ours always do.
alter role coverlane_worker set search_path = langgraph;
