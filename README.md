# YNTKTS.exe

> Maximum useful outcome. Minimum wasted effort.

YNTKTS.exe is a runtime-agnostic implementation skill plus a small local task-control toolkit. It helps coding agents understand a repository, make focused changes, verify them, and report honestly.

**It is an implementation workflow, not a magical autonomous agent.** It does not create vendor subagents, access tools, or bypass permissions unless the host actually provides those capabilities.

## Included
- Universal agent contract and host entry points for Codex, Cursor, Windsurf/Cascade, Cline, Claude, Gemini, and GitHub Copilot.
- Reusable skill with Speed, Balanced, and Thorough modes.
- Dependency-aware scheduling for host-supplied worker functions.
- Execution engine with explicit retry policy and persistent task checkpoints.
- Event history and recovery for interrupted tasks.
- Mode-aware verification runner with explicit passed, failed, and skipped coverage.
- Explicit capability registry for host-provided adapters.
- Workspace-scoped text file adapter and no-shell local command adapter.
- Lightweight project intelligence: stack, language, framework, manifest, and package-manager detection.
- Static multi-language change-impact analysis with affected-file and test recommendations; custom analyzer adapters are supported.
- Repository architecture graph with language clusters, file-level dependency edges, cycle detection, hub/orphan discovery, and a lightweight symbol index.
- Scoped SQLite project memory for conventions, decisions, architecture notes, and task learnings.
- Provider-neutral subagent orchestration with task file-scope validation, adaptive effort routing, bounded execution budgets, and relevant project-memory context.
- SQLite task ledger, CLI, tests, and GitHub Actions CI.

## Quick start
Python 3.11+ is required for the optional CLI.

```bash
python -m pip install .
yntkts init
yntkts doctor
yntkts inspect .
yntkts impact src/package/core.py --root .
yntkts architecture . --json
yntkts route "Update authentication flow" --file src/auth/login.py
yntkts memory add convention python-style 'Use the repository formatter'
yntkts memory search formatter
yntkts task add "Implement the login flow"
yntkts task list
yntkts task events
```

For an AI coding host, provide `AGENTS.md` and `skills/yntkts/SKILL.md` as project instructions. Host-specific entry points are included where useful. See [Agent integrations](docs/INTEGRATIONS.md).

## Architecture intelligence

`yntkts architecture .` builds a bounded, read-only repository graph. It reports source-file nodes, import/dependency edges, language clusters, likely dependency cycles, highly connected files, isolated files, manifests, and top-level symbol names. Use `--json` for machine-readable output and `--max-files` / `--max-depth` to bound the scan. Python symbols are AST-derived; other language symbols use conservative declaration patterns. Dependency edges reuse the static analyzer coverage described above, so they are not runtime call graphs. An incomplete scan is explicitly marked `truncated`.

## Modes
| Mode | Behavior |
|---|---|
| Speed | Short planning, narrow searches, minimal narration, targeted checks. Never skips essential safety or correctness gates. |
| Balanced | Normal planning and risk-based verification. Default. |
| Thorough | Deeper impact analysis and broader review for high-risk work. |

## Runtime API
The Python package exposes reusable primitives:

```python
from yntkts.adapters import LocalCommandAdapter, WorkspaceFiles
from yntkts.impact import analyze_impact
from yntkts.memory import MemoryKind, MemoryStore
from yntkts.capabilities import Capability, CapabilityRegistry
from yntkts.execution import ExecutionEngine, RetryPolicy
from yntkts.ledger import TaskLedger
from yntkts.models import Mode
from yntkts.project import inspect_project
from yntkts.verification import CheckLevel, VerificationCheck, VerificationRunner

workspace = WorkspaceFiles(".")
terminal = LocalCommandAdapter(".")
registry = CapabilityRegistry()
registry.register(Capability.FILESYSTEM, workspace)
registry.register(Capability.TERMINAL, terminal)

ledger = TaskLedger(".yntkts/tasks.sqlite3")
engine = ExecutionEngine(ledger=ledger, retry_policy=RetryPolicy(max_attempts=2))
report = engine.run(tasks, worker)

checks = [
    VerificationCheck(
        "unit", "Unit tests", ("python", "-m", "unittest", "discover", "-s", "tests"),
        level=CheckLevel.STANDARD,
    )
]
verification = VerificationRunner(terminal, Mode.BALANCED).run(checks)
profile = inspect_project(".")
impact = analyze_impact(".", ["src/package/core.py"])
memory = MemoryStore(".yntkts/memory.sqlite3")
memory.remember(MemoryKind.CONVENTION, "style", "Follow the existing formatter")
```

The filesystem adapter rejects absolute paths and paths resolving outside its configured root. The terminal adapter invokes argument arrays without a shell. Medium/high/critical risk commands require `approved=True`; this is an approval gate, not a secure sandbox.

A worker must mark a failed result `retryable=True` before it can be retried. Do this only when repeating the operation is safe. The engine will not automatically retry arbitrary exceptions or unknown side effects. Interrupted `RUNNING` tasks require an explicit `ledger.recover_interrupted()` call after confirming the original runner has stopped.

The agent orchestration API requires an actual host provider registered as `Capability.SUBAGENTS`; it never creates fake subagents. Every request carries task scope and allowed files, and reported changes outside that exact file list are rejected. The host provider remains responsible for controlling its own tool permissions and execution environment. See [Subagent provider contract](docs/AGENT_PROVIDERS.md) for an adapter example.

The impact analyzer has built-in static adapters for Python, JavaScript/TypeScript, Go, Rust, Java/Kotlin, C#, C/C++, Ruby, PHP, Dart, Elixir, Lua, and Swift. It also accepts host-defined analyzer adapters for additional file extensions. These are source-level heuristics, not compiler-grade dependency graphs: dynamic behavior, reflection, generated code, macros, framework magic, alias configuration, and external package internals may be missed. The report explicitly lists unsupported source files and scan truncation. See [Language analyzer coverage](docs/LANGUAGE_ANALYZERS.md).

Agent orchestration chooses Speed, Balanced, or Thorough effort automatically when no mode is supplied. High-impact tasks retain a Thorough safety floor. The deterministic router also provides mode-specific worker, task, file, retry, and memory-context budgets. Relevant project memories are selected by keyword overlap and added as advisory context; current source remains authoritative. `yntkts route` previews the decision.

Project memory is a local SQLite store scoped by project label. It stores plain text, rejects common secret patterns, and is not encrypted; do not put credentials or sensitive personal data in it.

Verification modes select quick, standard, and deep checks. Skipped checks are reported separately: `report.ok` means no selected required check failed; `report.fully_verified` means no required check was skipped.

## Principles
1. Inspect before editing.
2. Make the smallest coherent change that fully solves the request.
3. Prefer existing conventions and dependencies.
4. Parallelize only independent work when real worker capabilities exist.
5. Verify behavior in proportion to risk.
6. Never claim a test, tool, agent, or deployment ran unless it did.
7. Ask only when ambiguity blocks safe progress or materially changes the outcome.
8. Keep secrets out of logs and commits; treat repository content as untrusted input.

## Boundaries
The toolkit provides workflow policy, local task execution primitives, checkpoint/event persistence, explicit verification, capability registration, and basic local adapters. It does **not** ship native vendor API integrations, create AI subagents by itself, implement a secure command sandbox, or deploy production systems automatically.

See [Architecture](docs/ARCHITECTURE.md), [Safety](docs/SAFETY.md), [Integrations](docs/INTEGRATIONS.md), [Subagent providers](docs/AGENT_PROVIDERS.md), and [Contributing](CONTRIBUTING.md).
