# 10. Read each PDF in a separate, limited process

Status: accepted, 2026-12-22

## Context

A valid 2.2 KB PDF took 18 seconds and 494 MB to read, because repeated text compresses extremely well. Our host has 512 MB for everything. Checking the size of the file does not help, and a Python thread cannot be stopped.

## Decision

- The worker starts a new process for each PDF and gives it only the file: no database address and no API key.
- The process has a time limit of 120 seconds. On Linux it also gets 15 seconds of CPU time and 200 MB of memory.
- It reports when it starts reading. If it crashes or runs out of time after that, the run fails as `too_complex` and is not retried. If that happens before, the problem is ours, so the job is retried.

## Alternatives

- **Limits inside the parser:** `pdfplumber` has none for time or memory.
- **A process that stays running:** faster, but keeps its memory, and one file could affect the next.

## Consequences

- Each PDF takes about one second longer, or about seven seconds in total at 0.1 CPU.
- Windows has only the time limit, so development there is less protected.
- This limits what a file can use up. It is not a full sandbox: the process could still read files and use the network.
