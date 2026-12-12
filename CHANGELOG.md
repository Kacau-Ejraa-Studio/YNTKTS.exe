# Changelog

## 0.6.0

- Added bounded repository architecture graph generation with file-level dependency edges, language clusters, cycle detection, hubs, and orphan discovery.
- Added a lightweight symbol index using Python AST and conservative declaration patterns for other supported languages.
- Added the `yntkts architecture` CLI command with JSON output and scan limits.


## 0.5.1

- Fixed Dart plain relative imports in the static impact analyzer.
- Fixed Lua require resolution for common same-directory and root-based module layouts.
- Added regression coverage for both language resolvers.


## 0.5.0

- Added bounded static impact adapters for Python, JavaScript/TypeScript, Go, Rust, Java/Kotlin, C#, C/C++, Ruby, PHP, Dart, Elixir, Lua, and Swift.
- Added a public analyzer protocol for host-defined language and file-type extensions.
- Added explicit analyzer coverage and unsupported-file reporting.
- Added deterministic adaptive effort routing with high-risk effort floors and per-mode execution budgets.
- Added relevant project-memory context assembly for real host-provided subagents.
- Added path-scoped verification selection that preserves the full plan when impact data is incomplete.
- Added the `yntkts route` CLI preview and expanded multi-language and adaptive test coverage.
- Documented static analyzer heuristics and their language-specific boundaries.


## 0.4.0

- Added static Python change-impact analysis for transitive import dependents, affected tests, changed manifests, and unresolved paths.
- Added scoped SQLite project memory with upsert, list, search, and targeted deletion.
- Added secret-pattern rejection for project memory writes and documented its local plain-text boundary.
- Added provider-neutral subagent orchestration contracts with explicit capability registration and reported file-scope validation.
- Added CLI commands for impact analysis and project memory management.
- Added tests for impact analysis, memory persistence, and host-provider orchestration.
- Documented the host subagent provider contract and its security boundary.

## 0.3.0

- Added bounded repository inspection for languages, ecosystems, frameworks, manifests, and package managers.
- Added `yntkts inspect` with human-readable and JSON output.
- Hardened malformed manifest handling and excluded common generated/dependency directories from scans.
- Modernized SPDX license metadata and setuptools build requirement.

## 0.2.0

- Added a retry-aware execution engine with bounded attempts and explicit per-result retryability.
- Added persistent task event history and checkpoint-aware resume behavior.
- Added explicit recovery for interrupted RUNNING tasks, including task-scoped recovery.
- Added a capability registry for adapters actually supplied by the host.
- Added workspace-scoped text access and a local terminal adapter that uses argument arrays without a shell.
- Added risk-based approval gates, execution timeouts, output truncation, and basic secret redaction for local command output.
- Added a mode-aware verification runner for quick, standard, and deep checks.
- Added CLI commands for event inspection and interrupted-task recovery.
- Added tests, documentation, and a changelog.

## 0.1.0

- Established the universal agent contract and reusable skill.
- Added Speed, Balanced, and Thorough modes.
- Added task ledger, dependency-aware worker scheduler, command risk hints, CLI, tests, and CI.
