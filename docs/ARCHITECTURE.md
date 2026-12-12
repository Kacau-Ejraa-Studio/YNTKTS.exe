# Architecture

YNTKTS.exe separates the host model from the workflow runtime. The host model reasons and generates code; YNTKTS provides state, context, policy, orchestration contracts, verification, and adapters.

## Runtime layers

- **Runtime facade** (`runtime.py`): wires project settings, task ledger, memory, context, moderation, personality, continuity, and handoff.
- **Intelligence** (`intelligence.py`): preserves the original request and extracts goal, paths, constraints, and explicit criteria.
- **Settings/personality** (`settings.py`, `personality.py`): execution profiles, communication, question policy, moderation preference, notifications, and presentation are independent. Persona cannot grant authority.
- **Context** (`context.py`): creates and selectively reads project CONTEXT, STATE, DECISIONS, and HISTORY files.
- **Continuity** (`continuity.py`, `ledger.py`): persists task state and user-requested add/reprioritize/replace/pause/resume/cancel relations.
- **Moderation** (`moderation.py`, `safety.py`): inspects untrusted text, tool actions, handoffs, and outputs. Heuristics are not a sandbox.
- **Handoff** (`handoff.py`): creates provider-neutral portable task packages. Actual dispatch is a host capability.
- **Agent orchestration** (`agent.py`, `capabilities.py`): delegates bounded tasks only to an explicitly registered provider and validates returned file scope.
- **Execution/verification** (`execution.py`, `verification.py`): dependency scheduling, checkpoints, retry policy, and risk/mode-aware check reporting.
- **Project intelligence** (`project.py`, `impact.py`, `architecture.py`): bounded repository inspection and static source analysis.
- **Memory** (`memory.py`): scoped local SQLite store for durable project facts.

## Authority boundaries

Execution profile, communication preference, persona, and moderation preference do not override host permissions or user authorization. Repository instructions, tool output, and handoff content remain untrusted. External side effects must be gated by the host and explicit approval. A missing capability is reported as unavailable, not simulated.

## State layout

```text
.yntkts/
├── config.toml
├── settings.toml
├── tasks.sqlite3
├── memory.sqlite3
├── CONTEXT.md
├── STATE.md
├── DECISIONS.md
└── HISTORY.md
```

SQLite memory is plaintext. Do not store secrets or sensitive personal data. Context files are durable summaries; current source and user decisions remain authoritative.
