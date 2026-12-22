# 3. LangGraph runs the workflow; domain tables hold the truth

Status: accepted, 2026-12-22

## Context

LangGraph saves a checkpoint after each step and supports pauses for human input. Our data and its checkpoints are written in separate transactions, so a crash can fall between them. On resume, LangGraph runs the interrupted node again from its start.

## Decision

- Domain tables are the source of truth. Graph state holds only IDs and routing outcomes.
- Nodes are thin, call one use case, and are safe to run again.
- The run ID is the thread ID. Checkpoints use `sync` durability, so each is saved before the next step starts.
- Before invoking the graph, the worker reads its saved state and chooses to start, resume with a decision, continue after a crash, or do nothing. If a decision arrives before the pause is saved, the worker first continues to the pause.
- Draft versions are only inserted, never updated, and a workflow step never overwrites a value a person entered.
- Side effects have their own nodes, after the approval pause.

## Alternatives

- **A hand-written state machine:** fewer dependencies and a real option at this size. LangGraph provides tested pauses, resumption and step history that we would otherwise build.
- **Full documents and fields in graph state:** simpler nodes, but it duplicates customer data in tables that have no tenant column.

## Consequences

- Checkpoints contain almost no customer data, but are still treated as customer data.
- LangGraph writes checkpoints without checking our lease token. A stale worker's node fails on its domain write before its checkpoint is saved, so a late checkpoint can cause repeated work but not skipped work. Phase 1 tests this.
- Each node needs an upsert or an "already done" check.
