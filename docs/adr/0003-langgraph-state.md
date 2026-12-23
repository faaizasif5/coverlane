# 3. LangGraph runs the workflow; domain tables hold the truth

Status: accepted, 2026-12-22. Updated the same day after testing LangGraph 1.3.5 on Postgres.

## Context

LangGraph saves a checkpoint after each step and supports pauses for human input. Our data and its checkpoints are written in separate transactions, so a crash can fall between them. On resume, LangGraph runs the interrupted node again from its start.

## Decision

- Domain tables are the source of truth. Graph state holds only IDs and routing outcomes.
- Nodes are thin, call one use case, and are safe to run again.
- The run ID is the thread ID. Checkpoints use `sync` durability, so each is saved before the next step starts.
- The worker either starts the graph or continues it from its last saved step. The waiting step reads the person's decision from our `approvals` table and pauses only while there is none. Confirmed fields work the same way, through `field_confirmations`. LangGraph is never given the decision, so continuing is always safe to repeat.
- The run's new status and the completed job are saved in one transaction. A person can decide only once the run is `awaiting_approval`, so a decision cannot arrive while the job is still active.
- A step's error is replaced by one that holds only its type, because LangGraph saves the error text.
- LangSmith tracing is turned off in code. Environment variables alone would otherwise start uploading runs.
- Draft versions are only inserted, never updated, and a workflow step never overwrites a value a person entered.
- Side effects have their own nodes, after the approval pause.

## Alternatives

- **A hand-written state machine:** fewer dependencies and a real option at this size. LangGraph provides tested pauses, resumption and step history that we would otherwise build.
- **Full documents and fields in graph state:** simpler nodes, but it duplicates customer data in tables that have no tenant column.

## Consequences

- Checkpoints contain almost no customer data, but are still treated as customer data.
- LangGraph writes checkpoints without checking our lease token. A stale worker's node fails on its domain write before its checkpoint is saved, so a late checkpoint can cause repeated work but not skipped work. A late checkpoint can even move a finished run back, so whether a run is finished comes from `check_runs`, not from LangGraph. Tests cover this.
- Each node needs an upsert or an "already done" check.
