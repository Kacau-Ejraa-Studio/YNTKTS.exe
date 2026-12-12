# Changelog

## Unreleased — Safe change pipeline

- Added approval-gated, bounded workspace change sets with no-write previews, optimistic SHA-256 conflict checks, staged per-file replacement, and best-effort rollback.
- Added optional verification-backed apply with rollback on required check failures, while refusing to overwrite external edits during rollback.
- Added CLI preview/apply commands; applying requires an explicit --approve flag.
- Made retry policy suppress retries for tasks not explicitly marked idempotent by default.


## 0.7.0 — Agent Runtime Foundation

- Added unified YNTKTS agent facade and independent execution, communication, question, moderation, persona, and notification settings.
- Added editable presentation-only personality engine and request intent/acceptance-criteria extraction.
- Added moderation stages for user input, repository content, tool actions, model handoffs, and outputs.
- Added durable task continuity relations for pause, resume, cancel, replace, and reprioritize; expanded task statuses.
- Added first-run context manager for CONTEXT, STATE, DECISIONS, and HISTORY files with skip/defer and preserve-existing behavior.
- Added portable manual/parallel/review/debate/consensus handoff package generation with honest provider availability reporting.
- Added unified runtime facade, CLI settings/setup/status/request/handoff commands, docs, and platform tests.
- Clarified trust boundaries, plaintext memory limits, host capabilities, and the distinction between execution, safety, communication, and persona.

### Provider ecosystem expansion
- Added provider discovery catalogue for hosted, regional, niche, and local/self-hosted AI services.
- Added native Anthropic and Gemini text adapters and a common OpenAI-compatible adapter.
- Added bounded parallel multi-provider dispatch with partial-failure reporting.
- Added `yntkts providers` and explicit-cost-confirmed `yntkts complete` commands.
