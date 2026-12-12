# Architecture

1. **Instruction layer:** `AGENTS.md`, host entry points, and `skills/yntkts/SKILL.md`.
2. **Policy layer:** command risk hints in `safety.py`; not a sandbox or authorization system.
3. **State layer:** local SQLite task ledger in `ledger.py`.
4. **Orchestration layer:** dependency-aware scheduler for worker callables supplied by the host.
5. **CLI layer:** initialization, diagnostics, task tracking, and command assessment.

## Deliberate boundaries
- No vendor API clients are bundled.
- The scheduler does not create AI agents; the host supplies worker callables.
- The classifier is defense-in-depth guidance, not an execution boundary.
- The ledger is local project state, not a distributed database.
- Host instruction files point to one canonical contract to reduce drift.
