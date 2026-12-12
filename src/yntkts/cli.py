"""Command-line interface for the YNTKTS agent and local project tools."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

from . import __version__
from .adaptive import choose_effort
from .architecture import build_architecture_graph
from .context import ContextManager
from .changeset import (
    ChangeSet, ChangeSetApplier, ChangeSetApplyError,
    ChangeSetApprovalRequired, ChangeSetConflict, FileChange,
)
from .handoff import HandoffBuilder, HandoffMode
from .intelligence import analyze_request
from .ledger import TaskLedger
from .memory import MemoryKind, MemoryStore
from .models import Mode, TaskStatus
from .moderation import ModerationEngine
from .project import inspect_project
from .runtime import YNTKTSAgent
from .safety import assess_command
from .settings import (
    AgentSettings, ExecutionMode, SetupChoice, load_settings, save_settings,
)


def _root() -> Path:
    return Path.cwd()


def _ledger() -> TaskLedger:
    return TaskLedger(_root() / ".yntkts" / "tasks.sqlite3")


def _memory() -> MemoryStore:
    return MemoryStore(_root() / ".yntkts" / "memory.sqlite3")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="yntkts", description="YNTKTS.exe implementation agent")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="create starter configuration and context files")
    sub.add_parser("doctor", help="check local configuration and capabilities")

    changeset = sub.add_parser("changeset", help="preview or apply an approved workspace change set")
    changeset_sub = changeset.add_subparsers(dest="changeset_command", required=True)
    for action in ("preview", "apply"):
        changeset_action = changeset_sub.add_parser(action)
        changeset_action.add_argument("spec", help="JSON file describing the proposed file changes")
        changeset_action.add_argument("--json", action="store_true", dest="as_json")
        if action == "apply":
            changeset_action.add_argument("--approve", action="store_true", help="explicitly approve workspace file changes")
            changeset_action.add_argument("--approve-verification", action="store_true", help="separately approve verification command execution")

    providers = sub.add_parser("providers", help="list and search supported AI providers")
    providers.add_argument("--search", default="")
    providers.add_argument("--json", action="store_true", dest="as_json")

    complete = sub.add_parser("complete", help="send a prompt to one or more AI providers")
    complete.add_argument("--target", action="append", required=True, help="provider=model; repeat for parallel multi-provider calls")
    complete.add_argument("--prompt", required=True)
    complete.add_argument("--base-url", help="custom OpenAI-compatible endpoint (single target only)")
    complete.add_argument("--max-tokens", type=int, default=2048)
    complete.add_argument("--sequential", action="store_true")
    complete.add_argument("--confirm-cost", action="store_true", help="acknowledge possible provider charges")
    sub.add_parser("status", help="show agent configuration and unfinished work")

    setup = sub.add_parser("setup", help="initialize or defer project context setup")
    setup.add_argument("choice", nargs="?", choices=[item.value for item in SetupChoice], default="quick")

    inspect = sub.add_parser("inspect", help="summarize a repository's structure and stack")
    inspect.add_argument("path", nargs="?", default=".")
    inspect.add_argument("--json", action="store_true", dest="as_json")
    inspect.add_argument("--max-files", type=int, default=5000)
    inspect.add_argument("--max-depth", type=int, default=8)

    impact = sub.add_parser("impact", help="find files and tests affected by changed paths")
    impact.add_argument("files", nargs="+")
    impact.add_argument("--root", default=".")
    impact.add_argument("--json", action="store_true", dest="as_json")
    impact.add_argument("--max-files", type=int, default=10000)
    impact.add_argument("--max-depth", type=int, default=12)

    architecture = sub.add_parser("architecture", help="map repository dependencies and cycles")
    architecture.add_argument("path", nargs="?", default=".")
    architecture.add_argument("--json", action="store_true", dest="as_json")
    architecture.add_argument("--max-files", type=int, default=10000)
    architecture.add_argument("--max-depth", type=int, default=12)

    route = sub.add_parser("route", help="recommend effort mode and execution budget")
    route.add_argument("goal")
    route.add_argument("--file", action="append", default=[])
    route.add_argument("--changed-lines", type=int)
    route.add_argument("--mode", choices=("speed", "balanced", "thorough"))
    route.add_argument("--json", action="store_true", dest="as_json")

    request = sub.add_parser("request", help="normalize a request and extract its requirements")
    request.add_argument("prompt")

    settings = sub.add_parser("settings", help="view or change independent agent settings")
    settings_sub = settings.add_subparsers(dest="settings_command", required=True)
    settings_sub.add_parser("show", help="show current settings")
    update = settings_sub.add_parser("set", help="set one setting")
    update.add_argument("section", choices=("agent", "communication", "moderation", "personality", "notifications"))
    update.add_argument("key")
    update.add_argument("value")

    handoff = sub.add_parser("handoff", help="prepare a portable multi-model task package")
    handoff.add_argument("task")
    handoff.add_argument("--criterion", action="append", default=[])
    handoff.add_argument("--context", action="append", default=[])
    handoff.add_argument("--file", action="append", default=[])
    handoff.add_argument("--constraint", action="append", default=[])
    handoff.add_argument("--verify", action="append", default=[])
    handoff.add_argument("--provider", action="append", default=[], help="provider labels for a portable handoff")
    handoff.add_argument("--target", action="append", default=[], help="dispatch target as provider=model; repeat for multi-model modes")
    handoff.add_argument("--confirm-cost", action="store_true", help="acknowledge possible provider charges")
    handoff.add_argument("--max-tokens", type=int, default=2048)
    handoff.add_argument("--mode", choices=[item.value for item in HandoffMode], default="manual")
    handoff.add_argument("--json", action="store_true", dest="as_json")

    memory = sub.add_parser("memory", help="store and search persistent project memory")
    memory_sub = memory.add_subparsers(dest="memory_command", required=True)
    kinds = [kind.value for kind in MemoryKind]
    remember = memory_sub.add_parser("add")
    remember.add_argument("kind", choices=kinds)
    remember.add_argument("key")
    remember.add_argument("value")
    remember.add_argument("--scope", default="project")
    remember.add_argument("--tag", action="append", default=[])
    remember.add_argument("--source", default="")
    listing = memory_sub.add_parser("list")
    listing.add_argument("--scope", default="project")
    listing.add_argument("--kind", choices=kinds)
    listing.add_argument("--limit", type=int, default=100)
    search = memory_sub.add_parser("search")
    search.add_argument("query")
    search.add_argument("--scope", default="project")
    search.add_argument("--kind", choices=kinds)
    search.add_argument("--limit", type=int, default=100)
    forget = memory_sub.add_parser("forget")
    forget.add_argument("kind", choices=kinds)
    forget.add_argument("key")
    forget.add_argument("--scope", default="project")

    task = sub.add_parser("task", help="manage task continuity and event history")
    task_sub = task.add_subparsers(dest="task_command", required=True)
    add = task_sub.add_parser("add")
    add.add_argument("title")
    add.add_argument("--depends-on", action="append", default=[])
    add.add_argument("--file", action="append", default=[])
    events = task_sub.add_parser("events")
    events.add_argument("task_id", nargs="?")
    task_sub.add_parser("list")
    status = task_sub.add_parser("status")
    status.add_argument("task_id")
    status.add_argument("status", choices=[item.value for item in TaskStatus])
    relation = task_sub.add_parser("relate")
    relation.add_argument("task_id")
    relation.add_argument("relation", choices=("add", "reprioritize", "replace", "cancel", "pause", "resume"))
    relation.add_argument("--detail", default="")
    relation.add_argument("--replacement-task-id")
    task_sub.add_parser("recover")

    assess = sub.add_parser("assess", help="classify a command's likely risk")
    assess.add_argument("command", nargs=argparse.REMAINDER)
    return parser


def _print_memories(entries) -> None:
    for entry in entries:
        tags = f" [{', '.join(entry.tags)}]" if entry.tags else ""
        print(f"{entry.id} [{entry.kind.value}] {entry.key}: {entry.value}{tags}")
        if entry.source:
            print(f"  source: {entry.source}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "changeset":
        try:
            raw = json.loads(Path(args.spec).read_text(encoding="utf-8"))
            allowed_top = {"summary", "changes", "id", "verification"}
            if (
                not isinstance(raw, dict)
                or set(raw) - allowed_top
                or not {"summary", "changes"}.issubset(raw)
            ):
                raise ValueError("change set JSON requires summary and changes; optional fields are id and verification")
            if not isinstance(raw["summary"], str) or not isinstance(raw["changes"], list):
                raise ValueError("summary must be text and changes must be a list")
            changes = []
            for item in raw["changes"]:
                if not isinstance(item, dict) or set(item) - {"path", "content", "expected_sha256"}:
                    raise ValueError("each change must contain only path, content, and optional expected_sha256")
                if "path" not in item or "content" not in item:
                    raise ValueError("each change requires path and content (use null for deletion)")
                changes.append(FileChange(
                    path=item["path"],
                    content=item["content"],
                    expected_sha256=item.get("expected_sha256"),
                ))
            change_id = raw.get("id", uuid.uuid4().hex[:12])
            if not isinstance(change_id, str) or not change_id.strip():
                raise ValueError("id must be a non-empty string when provided")
            plan = ChangeSet(raw["summary"], tuple(changes), id=change_id)

            checks = []
            verification_items = raw.get("verification", [])
            if not isinstance(verification_items, list):
                raise ValueError("verification must be a list")
            from .verification import CheckLevel, VerificationCheck
            for item in verification_items:
                allowed_check = {"id", "label", "args", "level", "required", "timeout", "affected_paths"}
                if (
                    not isinstance(item, dict)
                    or set(item) - allowed_check
                    or not {"id", "label", "args"}.issubset(item)
                ):
                    raise ValueError("each verification check requires id, label, and args; only documented fields are accepted")
                if not isinstance(item["id"], str) or not isinstance(item["label"], str):
                    raise ValueError("verification id and label must be strings")
                command_args = item["args"]
                if (
                    not isinstance(command_args, list)
                    or not command_args
                    or any(not isinstance(value, str) or not value for value in command_args)
                ):
                    raise ValueError("verification args must be a non-empty list of non-empty strings")
                required = item.get("required", True)
                if not isinstance(required, bool):
                    raise ValueError("verification required must be boolean")
                affected = item.get("affected_paths", [])
                if not isinstance(affected, list) or any(not isinstance(value, str) for value in affected):
                    raise ValueError("affected_paths must be a list of strings")
                timeout = item.get("timeout")
                if timeout is not None and (
                    isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0
                ):
                    raise ValueError("verification timeout must be a positive number")
                checks.append(VerificationCheck(
                    id=item["id"],
                    label=item["label"],
                    args=tuple(command_args),
                    level=CheckLevel(item.get("level", "standard")),
                    required=required,
                    approved=getattr(args, "approve_verification", False),
                    timeout=float(timeout) if timeout is not None else None,
                    affected_paths=tuple(affected),
                ))

            # Keep preview genuinely read-only: opening the runtime facade creates its
            # SQLite state directory, so the CLI uses the same scoped applier directly.
            applier = ChangeSetApplier(_root())
            if args.changeset_command == "preview":
                preview = applier.preview(plan)
                if args.as_json:
                    payload = preview.to_dict()
                    payload["verification_checks"] = len(checks)
                    print(json.dumps(payload, indent=2))
                else:
                    print(f"Change set: {preview.change_set_id} — {preview.summary}")
                    for item in preview.items:
                        print(f"{item.action:7} {item.path} ({item.before_bytes} -> {item.after_bytes} bytes)")
                    print(f"Total data: {preview.total_bytes} bytes")
                    if checks:
                        print(f"Verification checks: {len(checks)} (not executed during preview)")
                    print("No files were changed. Review the preview before applying.")
                return 0

            if not args.approve:
                print("No files changed: review the preview, then pass --approve to apply.", file=sys.stderr)
                return 2
            if checks and not args.approve_verification:
                print("No files changed: verification commands require separate --approve-verification approval.", file=sys.stderr)
                return 2

            if checks:
                from .adapters import LocalCommandAdapter
                from .verification import VerificationRunner
                result = applier.apply_and_verify(
                    plan,
                    checks,
                    VerificationRunner(LocalCommandAdapter(_root()), Mode.BALANCED),
                    approved=True,
                )
            else:
                result = applier.apply(plan, approved=True)

            payload = {
                "change_set_id": result.change_set_id,
                "applied_paths": list(result.applied_paths),
                "rolled_back": result.rolled_back,
                "rollback_attempted": result.rollback_attempted,
                "rollback_error": result.rollback_error,
                "verified": result.verified,
                "verification": (
                    [
                        {
                            "check_id": item.check_id,
                            "label": item.label,
                            "required": item.required,
                            "passed": item.passed,
                            "skipped": item.skipped,
                            "error": item.error,
                            "duration_seconds": item.duration_seconds,
                        }
                        for item in result.verification.results
                    ] if result.verification else []
                ),
            }
            if args.as_json:
                print(json.dumps(payload, indent=2))
            else:
                print(f"Applied {len(result.applied_paths)} file change(s): " + ", ".join(result.applied_paths))
                if result.rollback_attempted:
                    print("Verification did not pass; rollback " + ("completed." if result.rolled_back else "was incomplete."))
                elif result.verification:
                    print("Verification: " + ("passed." if result.verified else "incomplete."))
            return 1 if checks and not result.verified else 0
        except (OSError, ValueError, TypeError, KeyError, ChangeSetConflict,
                ChangeSetApprovalRequired, json.JSONDecodeError) as exc:
            print(f"Change set rejected: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 2
        except ChangeSetApplyError as exc:
            print(f"Change set failed: {exc}", file=sys.stderr)
            return 1

    if args.command == "init":
        config_dir = _root() / ".yntkts"
        config_dir.mkdir(parents=True, exist_ok=True)
        config = config_dir / "config.toml"
        if not config.exists():
            config.write_text(
                '[yntkts]\nmode = "balanced"\nmax_workers = 3\n'
                'database = ".yntkts/tasks.sqlite3"\n'
                'memory_database = ".yntkts/memory.sqlite3"\n',
                encoding="utf-8",
            )
            print(f"Created {config}")
        else:
            print(f"Kept existing {config}")
        settings_path = config_dir / "settings.toml"
        if not settings_path.exists():
            save_settings(AgentSettings(), settings_path)
            print(f"Created {settings_path}")
        result = ContextManager(_root()).setup(SetupChoice.QUICK)
        print(f"Context files created: {', '.join(result.created) or 'none'}")
        _ledger()
        _memory()
        return 0

    if args.command == "providers":
        from .providers import search_providers
        found = search_providers(args.search)
        if args.as_json:
            print(json.dumps([{
                "id": item.id, "label": item.label, "api_style": item.style.value,
                "base_url": item.base_url, "api_key_env": item.api_key_env,
                "models_hint": item.models_hint, "local": item.local, "notes": item.notes,
            } for item in found], indent=2))
        else:
            for item in found:
                credential = "not required" if item.local and not item.api_key_env else (
                    "required" if item.api_key_env else "host-configured"
                )
                print(f"{item.id:16} {item.label} [{item.style.value}] credential={credential}")
                if item.notes:
                    print(f"  {item.notes}")
            print(f"\\n{len(found)} provider(s)")
        return 0

    if args.command == "complete":
        if not args.confirm_cost:
            print("No request sent: add --confirm-cost to acknowledge possible provider charges.", file=sys.stderr)
            return 2
        from .providers import ProviderRouter, ProviderTarget
        from .moderation import ModerationStage
        input_check = ModerationEngine().inspect_text(
            args.prompt, stage=ModerationStage.USER_INPUT
        )
        if input_check.verdict.value != "allow":
            print("Request blocked by input moderation; remove secrets or resolve flagged instructions before dispatch.", file=sys.stderr)
            return 2
        targets = []
        for raw in args.target:
            if "=" not in raw:
                print(f"Invalid --target {raw!r}; expected provider=model.", file=sys.stderr)
                return 2
            provider, model = raw.split("=", 1)
            if not provider.strip() or not model.strip():
                print(f"Invalid --target {raw!r}; expected provider=model.", file=sys.stderr)
                return 2
            targets.append(ProviderTarget(provider.strip(), model.strip(), args.base_url))
        if args.base_url and len(targets) != 1:
            print("--base-url can only be used with one target.", file=sys.stderr)
            return 2
        report = ProviderRouter().dispatch(
            tuple(targets), args.prompt, max_tokens=args.max_tokens,
            parallel=not args.sequential,
        )
        for result in report.results:
            output_check = ModerationEngine().sanitize_output(result.content)
            if output_check.verdict.value == "block":
                print(f"\\n## {result.provider} / {result.model}\\n[response withheld: possible secret detected]")
                continue
            print(f"\\n## {result.provider} / {result.model}\\n{output_check.sanitized_text or result.content}")
            if output_check.findings:
                print("WARNING: response contains instruction-like content; treat it as untrusted data.")
            if result.usage:
                print("Usage: " + json.dumps(result.usage, sort_keys=True))
        for provider, error in report.failures:
            print(f"\\n## {provider} failed\\n{error}", file=sys.stderr)
        return 0 if report.results and not report.failures else (1 if report.failures else 2)

    if args.command == "setup":
        result = ContextManager(_root()).setup(SetupChoice(args.choice))
        print(f"Setup: {result.choice.value}")
        print(f"Created: {', '.join(result.created) or 'none'}")
        print(f"Preserved: {', '.join(result.preserved) or 'none'}")
        print(f"Deferred: {'yes' if result.deferred else 'no'}")
        return 0

    if args.command == "status":
        agent = YNTKTSAgent.open(_root())
        print(json.dumps(agent.status(), indent=2))
        return 0

    if args.command == "doctor":
        try:
            agent = YNTKTSAgent.open(_root())
            print(f"YNTKTS.exe {__version__}")
            print(f"Execution profile: {agent.settings.execution_mode.value}")
            print(f"Effort mapping: {agent.settings.effort_mode}")
            print(f"Communication: {agent.settings.communication_mode.value}")
            print(f"Moderation: {agent.settings.moderation_mode.value}")
            print(f"Task ledger: {agent.ledger.path}")
            print(f"Project memory: {agent.memory.path}")
            print("Subagents: unavailable until a real host provider is registered")
            return 0
        except (OSError, ValueError) as exc:
            print(f"Configuration error: {exc}", file=sys.stderr)
            return 1

    if args.command == "settings":
        path = _root() / ".yntkts" / "settings.toml"
        current = load_settings(path)
        if args.settings_command == "show":
            print(json.dumps({
                "execution_mode": current.execution_mode.value,
                "effort_mode": current.effort_mode,
                "communication_mode": current.communication_mode.value,
                "ask_question_mode": current.ask_question_mode.value,
                "moderation_mode": current.moderation_mode.value,
                "persona": current.persona.__dict__,
                "notifications": [item.value for item in current.notifications],
            }, indent=2))
            return 0
        key = args.key
        values = {key: args.value}
        if key not in {
            "execution_mode", "mode", "ask_questions", "name", "presentation",
            "tone", "humor", "verbosity", "custom_instructions", "enabled",
        }:
            print(f"Unsupported setting key: {key}", file=sys.stderr)
            return 2
        if key == "execution_mode":
            values[key] = ExecutionMode(args.value).value
        updated = current.with_updates(args.section, values)
        save_settings(updated, path)
        print(f"Updated {args.section}.{key}")
        return 0

    if args.command == "request":
        result = analyze_request(args.prompt)
        print(json.dumps({
            "goal": result.goal,
            "normalized": result.normalized,
            "file_scope": result.file_scope,
            "acceptance_criteria": result.acceptance_criteria,
            "constraints": result.constraints,
            "warnings": result.warnings,
        }, indent=2))
        return 0

    if args.command == "handoff":
        plan = HandoffBuilder(ModerationEngine(load_settings().moderation_mode)).build(
            task=args.task,
            acceptance_criteria=tuple(args.criterion),
            relevant_context=tuple(args.context),
            files=tuple(args.file),
            constraints=tuple(args.constraint),
            verification=tuple(args.verify),
            mode=HandoffMode(args.mode),
            providers=tuple(args.provider),
        )
        if args.target:
            if not args.confirm_cost:
                print("No provider contacted: add --confirm-cost to acknowledge possible charges.", file=sys.stderr)
                return 2
            from .handoff_dispatch import HandoffDispatcher
            from .providers import ProviderTarget
            targets = []
            for raw in args.target:
                if "=" not in raw:
                    print(f"Invalid --target {raw!r}; expected provider=model.", file=sys.stderr)
                    return 2
                provider, model = raw.split("=", 1)
                if not provider.strip() or not model.strip():
                    print(f"Invalid --target {raw!r}; expected provider=model.", file=sys.stderr)
                    return 2
                targets.append(ProviderTarget(provider.strip(), model.strip()))
            try:
                report = HandoffDispatcher(
                    moderation=ModerationEngine(load_settings().moderation_mode)
                ).dispatch(plan, tuple(targets), max_tokens=args.max_tokens)
            except ValueError as exc:
                print(f"Handoff dispatch rejected: {exc}", file=sys.stderr)
                return 2
            if args.as_json:
                print(json.dumps(report.to_dict(), indent=2))
            else:
                print(f"Mode: {report.mode}")
                print(f"Completed: {'yes' if report.completed else 'no'}")
                for turn in report.turns:
                    print(f"\\n## {turn.role}: {turn.provider} / {turn.model}\\n{turn.content}")
                    if turn.warning:
                        print("WARNING: " + turn.warning)
                for provider, error in report.failures:
                    print(f"\\n## {provider} failed\\n{error}", file=sys.stderr)
            return 0 if report.completed else 1
        if args.as_json:
            print(HandoffBuilder.export_json(plan))
        else:
            print(f"Mode: {plan.mode.value}")
            print(f"Executable dispatch: {'yes' if plan.executable else 'no'}")
            print(f"Reason: {plan.reason}")
            for package in plan.packages:
                print(package.to_markdown())
        return 0 if plan.packages else 1

    if args.command == "inspect":
        profile = inspect_project(args.path, max_files=args.max_files, max_depth=args.max_depth)
        if args.as_json:
            print(json.dumps(profile.to_dict(), indent=2))
        else:
            print(f"Project: {profile.root}")
            print(f"Files scanned: {profile.files_scanned}" + (" (truncated)" if profile.truncated else ""))
            print(f"Languages: {', '.join(profile.languages) or 'not detected'}")
            print(f"Ecosystems: {', '.join(profile.ecosystems) or 'not detected'}")
            print(f"Frameworks: {', '.join(profile.frameworks) or 'not detected'}")
            print(f"Package managers: {', '.join(profile.package_managers) or 'not detected'}")
        return 0

    if args.command == "impact":
        from .impact import analyze_impact
        report = analyze_impact(args.root, args.files, max_files=args.max_files, max_depth=args.max_depth)
        if args.as_json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            print(f"Changed: {', '.join(report.changed_files) or 'none'}")
            print(f"Impacted: {', '.join(report.impacted_files) or 'not detected'}")
            print(f"Recommended tests: {', '.join(report.recommended_tests) or 'not detected'}")
            print(f"Languages analyzed: {', '.join(report.languages_analyzed) or 'none'}")
            if report.unsupported_files:
                print(f"Unsupported source files: {', '.join(report.unsupported_files)}")
            if report.truncated:
                print("WARNING: scan truncated; report is incomplete.")
        return 0

    if args.command == "architecture":
        graph = build_architecture_graph(args.path, max_files=args.max_files, max_depth=args.max_depth)
        if args.as_json:
            print(json.dumps(graph.to_dict(), indent=2))
        else:
            print(f"Project: {graph.root}")
            print(f"Files: {len(graph.nodes)} nodes, {len(graph.edges)} dependency edges")
            print(f"Cycles: {len(graph.cycles)}")
            print("Architecture hubs: " + (", ".join(graph.hubs) or "none detected"))
            if graph.truncated:
                print("WARNING: scan truncated; graph is incomplete.")
        return 0

    if args.command == "route":
        decision = choose_effort(args.goal, args.file, changed_lines=args.changed_lines, requested_mode=args.mode)
        if args.as_json:
            print(json.dumps(decision.to_dict(), indent=2))
        else:
            print(f"Recommended mode: {decision.mode.value}")
            print(f"Risk: {decision.risk.value}")
            print(f"Reasons: {'; '.join(decision.reasons)}")
            print(f"Budget: {decision.budget}")
        return 0

    if args.command == "memory":
        store = _memory()
        try:
            if args.memory_command == "add":
                entry = store.remember(MemoryKind(args.kind), args.key, args.value,
                                       scope=args.scope, tags=tuple(args.tag), source=args.source)
                print(f"Remembered {entry.id}: [{entry.kind.value}] {entry.key}")
            elif args.memory_command == "list":
                kind = MemoryKind(args.kind) if args.kind else None
                _print_memories(store.list(scope=args.scope, kind=kind, limit=args.limit))
            elif args.memory_command == "search":
                kind = MemoryKind(args.kind) if args.kind else None
                _print_memories(store.search(args.query, scope=args.scope, kind=kind, limit=args.limit))
            else:
                removed = store.forget(MemoryKind(args.kind), args.key, scope=args.scope)
                print("Forgot memory." if removed else "No matching memory found.")
        except (OSError, ValueError, KeyError) as exc:
            print(f"Memory operation failed: {exc}", file=sys.stderr)
            return 1
        return 0

    if args.command == "task":
        ledger = _ledger()
        if args.task_command == "add":
            task = ledger.add(args.title, tuple(args.depends_on), tuple(args.file))
            print(f"Added {task.id}: {task.title}")
        elif args.task_command == "list":
            agent = YNTKTSAgent.open(_root())
            print(json.dumps(agent.continuity.snapshot(), indent=2))
        elif args.task_command == "events":
            for event in ledger.events(args.task_id):
                print(f"{event['created_at']} {event['task_id']} {event['event']}: {event['detail']}")
        elif args.task_command == "status":
            ledger.set_status(args.task_id, TaskStatus(args.status))
            print(f"Updated {args.task_id}: {args.status}")
        elif args.task_command == "relate":
            from .continuity import TaskContinuity, TaskRelation
            TaskContinuity(ledger).relate(
                args.task_id, TaskRelation(args.relation), detail=args.detail,
                replacement_task_id=args.replacement_task_id,
            )
            print(f"Recorded {args.relation} for {args.task_id}")
        elif args.task_command == "recover":
            recovered = ledger.recover_interrupted()
            print(f"Recovered {len(recovered)} task(s): " + (", ".join(recovered) if recovered else "none"))
            print("Only recover after confirming the original runner has stopped.")
        return 0

    if args.command == "assess":
        command = " ".join(args.command)
        if not command:
            print("Provide a command to assess.", file=sys.stderr)
            return 2
        result = assess_command(command)
        print(f"Risk: {result.risk.value}")
        print(f"Approval recommended: {'yes' if result.approval_recommended else 'no'}")
        for reason in result.reasons:
            print(f"- {reason}")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
