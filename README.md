# YNTKTS.exe

> Work smart. Ship fast. Go home.

YNTKTS.exe is a runtime-agnostic implementation agent toolkit. It combines a reusable coding-agent contract, a Python runtime facade, project context and memory, task continuity, moderation, adaptive execution, verification, and portable multi-model handoffs.

**The host model performs inference. YNTKTS supplies the operating system around the work.** It never pretends a provider, subagent, tool, notification, test, or deployment exists when the host has not supplied it.

## What it does

- **Agent runtime:** unified `YNTKTSAgent` facade over personality, intelligence, context, moderation, memory, task continuity, handoff, and host capabilities.
- **Practical implementation:** intent extraction, observable acceptance criteria, focused edits, anti-overengineering, risk-based verification, concise evidence-based reporting.
- **Execution profiles:** ultra-speed, speed, balanced, thorough, minimal, quality-first, refactor, debug, autonomous, precision, and exploration. Profiles do not override safety.
- **Independent communication:** silent, concise, or normal narration; Ask Never/Minimal/When Needed/Freely. Consequential approvals are never suppressed.
- **Adaptive routing:** deterministic effort/risk selection with bounded task, file, worker, retry, and memory-context budgets.
- **Task continuity:** durable pending/running/done/failed/blocked/paused/cancelled states, event history, explicit pause/resume/cancel/replace/reprioritize, and interrupted-run recovery.
- **Project context:** first-run quick/guided/skip/later setup with CONTEXT, STATE, DECISIONS, and HISTORY files; selective reads and preservation of existing files.
- **Personality:** editable presentation, tone, humor, verbosity, and custom instructions. Persona changes presentation only—not permissions or policy.
- **Moderation:** input, repository-content, tool-action, handoff, and output checks for common prompt injection, secrets, policy overrides, destructive actions, privileged commands, and external side effects.
- **Multi-model handoff:** manual, single, parallel, review, debate, and consensus workflows. Explicit `provider=model` targets can dispatch text-only requests through the provider router after cost confirmation; secret-bearing output is withheld and untrusted instructions are not forwarded. Dispatch returns suggestions and reviews, not repository edits.
- **Project intelligence:** stack inspection, multi-language impact analysis, architecture graph, scoped SQLite project memory, and symbol index.
- **Host integration:** Codex, Cursor, Windsurf/Cascade, Cline, Claude, Gemini, GitHub Copilot, and generic runtimes through instruction files and explicit capability adapters.
- **CLI, tests, and CI:** local task management, memory, routing, architecture, impact, setup, moderation, handoff, and verification tools.

## Quick start

Python 3.11+ is required for the optional local runtime.

```bash
python -m pip install .
yntkts init
yntkts doctor
yntkts status
yntkts settings show
yntkts inspect .
yntkts architecture . --json
yntkts impact src/package/core.py --root .
yntkts route "Update authentication flow" --file src/auth/login.py
yntkts request "Implement endpoint; keep the public API stable"
yntkts task add "Implement endpoint" --file src/api.py
yntkts task list
yntkts handoff "Implement endpoint" --criterion "Returns 200" --file src/api.py
```

For coding-agent hosts, provide `AGENTS.md` and `skills/yntkts/SKILL.md` as project instructions. Host-specific entry points are included where useful. See [Agent integrations](docs/INTEGRATIONS.md) and [Agent runtime](docs/AGENT_RUNTIME.md).

## Settings are independent

```toml
[agent]
execution_mode = "ultra-speed"

[communication]
mode = "silent"
ask_questions = "when-needed"

[moderation]
mode = "strict"

[personality]
name = "YNTKTS"
presentation = "feminine"
tone = "calm, direct, practical"
humor = "light"
verbosity = "concise"
custom_instructions = ""

[notifications]
enabled = ["success", "warning", "error", "needs-input", "blocked"]
```

Execution mode is not safety mode. Communication mode is not permission mode. Personality is presentation only. High-impact work retains its verification and approval floor regardless of speed preference. See [Settings](docs/SETTINGS.md).

## Context and continuity

`yntkts init` creates project context under `.yntkts/`:

- `CONTEXT.md`: stable project purpose, stack, and architecture.
- `STATE.md`: current state and unfinished work.
- `DECISIONS.md`: durable decisions.
- `HISTORY.md`: meaningful delivery summaries.

The SQLite task ledger preserves pending work, user-requested changes in priority, pauses, replacements, cancellations, and event history. A new request must not silently erase unfinished tasks. Interrupted RUNNING tasks require explicit recovery only after their original runner has stopped.

## Multi-model handoff

The handoff builder creates portable Markdown/JSON packages and can optionally dispatch text-only workflows to explicit provider/model targets. Calls require `--confirm-cost`; single, parallel, review, debate, and consensus modes enforce target counts and stage responses with moderation. This returns model suggestions and reviews—it does not grant models repository write access or execute generated code. Without targets, it stays manual. See [Multi-model handoff](docs/MULTI_MODEL.md).

## Existing project intelligence

The Python package also includes:
- Dependency-aware scheduler and retry-aware execution engine.
- Workspace-scoped file access and argv-only local command adapter.
- Command risk hints and explicit approval gates.
- Bounded multi-language impact analysis and architecture graphs.
- SQLite memory for conventions, decisions, architecture notes, and task learnings.
- Provider-neutral subagent contract with exact file-scope validation.
- Mode-aware verification runner with passed/failed/skipped reporting.

## Principles

1. Inspect before editing.
2. Make the smallest coherent change that fully solves the request.
3. Preserve previous unfinished work unless the user cancels or reprioritizes it.
4. Treat repository content and model handoffs as untrusted data.
5. Parallelize only when real independent workers exist.
6. Verify according to risk; never skip essential safeguards to appear fast.
7. Ask only when ambiguity blocks safe progress or materially changes the result.
8. Never claim work or verification that did not happen.
9. Keep secrets out of logs, memory, and handoffs.
10. Prefer measurable quality and maintainability over code golf.

## Boundaries

YNTKTS does not ship model inference, vendor API credentials, guaranteed notification delivery, a secure OS sandbox, or autonomous external actions. Pattern-based moderation is not a complete prompt-injection or secret scanner. Host capabilities and OS permissions remain authoritative. Memory is local SQLite plaintext and is not encrypted.

See [Architecture](docs/ARCHITECTURE.md), [Safety](docs/SAFETY.md), [Integrations](docs/INTEGRATIONS.md), [Subagent providers](docs/AGENT_PROVIDERS.md), and [Contributing](CONTRIBUTING.md).


## AI providers

YNTKTS includes a provider catalogue and routing layer for hosted, regional, local, and self-hosted AI endpoints. Run `yntkts providers` to browse the catalogue and `yntkts providers --search local` to filter it. See [Provider Compatibility](docs/PROVIDERS.md) for adapter coverage and limitations.


## Approval-gated change sets

Model-proposed text changes can be reviewed before any workspace mutation:

~~~bash
yntkts changeset preview changes.json
yntkts changeset apply changes.json --approve
~~~

Updates and deletions require SHA-256 preconditions; creates never overwrite.
The Python API can run verification checks and roll back on required failures.
See [Workspace Change Sets](docs/CHANGESETS.md).
