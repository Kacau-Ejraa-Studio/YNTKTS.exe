# Agent integrations

YNTKTS keeps one canonical operating contract and adds small host entry points. Keep the host-specific files short; the detailed workflow lives in `skills/yntkts/SKILL.md`.

| Host | Project entry point |
|---|---|
| OpenAI Codex | `AGENTS.md` |
| Cursor | `AGENTS.md` and `.cursor/rules/yntkts.mdc` |
| Windsurf / Cascade | `AGENTS.md` |
| Cline | `AGENTS.md` and `.clinerules/yntkts.md` |
| Claude Code | `CLAUDE.md` |
| Gemini CLI | `GEMINI.md` |
| GitHub Copilot | `.github/copilot-instructions.md` |

These entry points reference the same instructions. They do not install tools, grant permissions, or activate AI subagents.

## Installation

1. Add the repository's root instruction file to the project's instruction context.
2. Use the host-specific entry point when the host supports it.
3. Keep `skills/yntkts/SKILL.md` available as the canonical reusable workflow.
4. Confirm the host actually loaded the rules before relying on them.

## Host documentation

- [OpenAI Codex project guidance](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- [Cursor project rules and AGENTS.md](https://cursor.com/docs/rules)
- [Cline workspace rules](https://github.com/cline/cline/blob/main/docs/customization/cline-rules.mdx)
- [Windsurf / Cascade memories and rules](https://docs.devin.ai/desktop/cascade/memories)

Host behavior and configuration can change. Check the linked host documentation when updating these adapters. YNTKTS's core workflow remains host-independent.
