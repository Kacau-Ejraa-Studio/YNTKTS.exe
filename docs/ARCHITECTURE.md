# Architecture

## Layers

1. **Instruction layer:** `AGENTS.md`, host entry points, and `skills/yntkts/SKILL.md`.
2. **Policy layer:** command risk hints in `safety.py`; not a sandbox or authorization system.
3. **State layer:** `ledger.py` stores tasks and an append-only task event history in SQLite.
4. **Scheduling layer:** `orchestrator.py` respects task dependencies and declared shared-file conflicts.
5. **Execution layer:** `execution.py` records attempts, retries only explicitly retryable failures, and resumes from persisted task status.
6. **Verification layer:** `verification.py` selects quick, standard, and deep checks by operating mode and reports skipped coverage.
7. **Adapter layer:** `adapters.py` offers workspace-scoped text access and no-shell subprocess execution.
8. **Capability layer:** `capabilities.py` tracks adapters explicitly supplied by the host.
9. **Project intelligence:** `project.py` scans repository structure and manifest metadata without running project code.
10. **CLI layer:** initialization, diagnostics, project inspection, task tracking, event inspection, recovery, and command assessment.

## Project inspection

- Scans a bounded number of files to avoid unbounded repository traversal.
- Skips common generated, dependency, cache, and state directories.
- Detects languages from source extensions and ecosystems/package managers from manifest markers.
- Reads only supported dependency manifests to identify common framework dependencies; it never executes project code.
- Reports when the configured scan limit is reached so an incomplete inventory is not presented as complete.

## Host integration

`AGENTS.md` and `skills/yntkts/SKILL.md` are canonical. Small host entry points are provided for Codex, Cursor, Windsurf/Cascade, Cline, Claude Code, Gemini CLI, and GitHub Copilot. See [INTEGRATIONS.md](INTEGRATIONS.md) for the supported file locations and upstream documentation.

## Execution lifecycle

- Pending tasks are scheduled only after their dependencies complete.
- Tasks declaring overlapping files are placed in separate batches.
- A worker may request a retry by returning `retryable=True`; the retry policy caps attempts.
- Generic exceptions are not retried by default because side effects may already have occurred.
- The ledger records task creation, status changes, attempts, retries, and completion.
- A process interrupted while a task is `RUNNING` requires explicit recovery. The engine refuses to silently run it twice.
- Completed checkpoints are skipped. Previously failed tasks must be explicitly reset to `pending` before a deliberate retry.

## Verification lifecycle

- Each check declares an argv, a level (quick, standard, or deep), and whether it is required.
- Speed runs quick checks; Balanced adds standard checks; Thorough runs all levels.
- Every check is executed serially through the configured command adapter.
- Failures, timeouts, approval blocks, and skipped checks are reported explicitly.
- A report distinguishes passing selected checks from complete required-check coverage.

## Adapter boundaries

- Workspace file paths are resolved and checked against the configured root.
- Local commands are passed as argument arrays with `shell=False`.
- Medium, high, and critical risk commands require explicit approval.
- Output is truncated and likely credential values are redacted.
- These controls reduce accidental misuse; they are not a secure sandbox against hostile code or processes.

## Deliberate boundaries

- No vendor API clients are bundled.
- The scheduler does not create AI agents; the host supplies worker callables.
- Capability registry entries are declarations from the host, not automatic discovery.
- The classifier is defense-in-depth guidance, not an execution boundary.
- The ledger is local project state, not a distributed database.
