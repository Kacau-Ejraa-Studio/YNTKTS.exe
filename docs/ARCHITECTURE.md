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
10. **Architecture intelligence:** `architecture.py` builds bounded source dependency graphs, language clusters, cycle components, hubs/orphans, and a lightweight symbol index without executing project code.
11. **CLI layer:** initialization, diagnostics, project inspection, architecture mapping, task tracking, event inspection, recovery, and command assessment.

## Project inspection

- Scans a bounded number of files to avoid unbounded repository traversal.
- Skips common generated, dependency, cache, and state directories.
- Detects languages from source extensions and ecosystems/package managers from manifest markers.
- Reads only supported dependency manifests to identify common framework dependencies; it never executes project code.
- Reports when the configured scan limit is reached so an incomplete inventory is not presented as complete.

## Change impact

- Uses a bounded source index and language adapters without executing repository code.
- Built-ins cover Python, JS/TS, Go, Rust, Java/Kotlin, C#, C/C++, Ruby, PHP, Dart, Elixir, Lua, and Swift; hosts can register additional extension adapters.
- Traverses reverse dependency edges to find direct and transitive dependents, likely tests, and related manifests.
- Reports analyzed languages, unsupported source files, unresolved paths, and scan truncation.
- Parsers are static heuristics. Dynamic imports, reflection, generated code, macros, framework conventions, alias configuration, and runtime behavior are not guaranteed; see LANGUAGE_ANALYZERS.md.

## Project memory

- Stores scoped entries by kind/key/scope in a local SQLite database.
- Supports upsert, listing, literal search, and targeted deletion.
- Rejects common credential-like values; storage is plain text and must not contain secrets.
- Memory is advisory context. Re-check current source before treating a remembered decision as current truth.

## Adaptive execution

- `adaptive.py` routes work to Speed, Balanced, or Thorough using explainable risk and complexity heuristics.
- High-impact paths and task categories impose a Thorough floor even when Speed is requested.
- Each mode defines bounded worker, task, file, retry, and memory-context budgets.
- The router is a planning aid, not a security boundary; host permissions and approval checks remain authoritative.

## Agent orchestration

- The provider protocol accepts structured requests with role, goal, adaptive operating mode, acceptance criteria, relevant memory context, and allowed file paths.
- The orchestrator requires a registered `SUBAGENTS` capability and delegates independent tasks through the existing dependency/conflict scheduler.
- Provider responses are checked for matching task IDs and reported changed paths within the task's declared file scope.
- Review and research roles are read-only at the response-contract level.
- No vendor API provider ships in the core package. Hosts must implement and register their own provider, including permissions, cancellation, deadlines, and actual tool-level write restrictions.

## Host integration

`AGENTS.md` and `skills/yntkts/SKILL.md` are canonical. Small host entry points are provided for Codex, Cursor, Windsurf/Cascade, Cline, Claude Code, Gemini CLI, and GitHub Copilot. See [INTEGRATIONS.md](INTEGRATIONS.md) for supported file locations and [AGENT_PROVIDERS.md](AGENT_PROVIDERS.md) for the provider contract.

## Execution lifecycle

- Pending tasks are scheduled only after their dependencies complete.
- Tasks declaring overlapping files are placed in separate batches.
- A worker may request a retry by returning `retryable=True`; the retry policy caps attempts.
- Generic exceptions are not retried by default because side effects may already have occurred.
- The ledger records task creation, status changes, attempts, retries, and completion.
- A process interrupted while a task is `RUNNING` requires explicit recovery. The engine refuses to silently run it twice.
- Completed checkpoints are skipped. Previously failed tasks must be explicitly reset to `pending` before a deliberate retry.

## Change-aware verification

- Verification checks may declare affected repository paths.
- A complete impact report selects checks whose paths intersect impacted files, while unscoped checks remain in the plan.
- If impact scanning is truncated, unresolved, or empty, the selector preserves the full check plan.
- Selection is advisory and does not execute checks automatically.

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
