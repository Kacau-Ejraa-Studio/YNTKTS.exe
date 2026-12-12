# Changelog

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
