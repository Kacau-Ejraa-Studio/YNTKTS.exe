# Architecture

## Layers

1. **Instruction layer:** `AGENTS.md`, host entry points, and `skills/yntkts/SKILL.md`.
2. **Policy layer:** command risk hints in `safety.py`; not a sandbox or authorization system.
3. **State layer:** `ledger.py` stores tasks and an append-only task event history in SQLite.
4. **Scheduling layer:** `orchestrator.py` respects task dependencies and declared shared-file conflicts.
5. **Execution layer:** `execution.py` records attempts, retries only explicitly retryable failures, and resumes from persisted task status.
6. **Capability layer:** `capabilities.py` tracks adapters explicitly supplied by the host.
7. **CLI layer:** initialization, diagnostics, task tracking, and command assessment.

## Execution lifecycle

- Pending tasks are scheduled only after their dependencies complete.
- Tasks declaring overlapping files are placed in separate batches.
- A worker may request a retry by returning `retryable=True`; the retry policy caps attempts.
- Generic exceptions are not retried by default because side effects may already have occurred.
- The ledger records task creation, status changes, attempts, retries, and completion.
- A process interrupted while a task is `RUNNING` requires explicit recovery. The engine refuses to silently run it twice.

## Deliberate boundaries

- No vendor API clients are bundled.
- The scheduler does not create AI agents; the host supplies worker callables.
- Capability registry entries are declarations from the host, not automatic discovery.
- The classifier is defense-in-depth guidance, not an execution boundary.
- The ledger is local project state, not a distributed database.
