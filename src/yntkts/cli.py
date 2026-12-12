"""Command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .adaptive import choose_effort
from .architecture import build_architecture_graph
from .config import load_config
from .impact import analyze_impact
from .ledger import TaskLedger
from .memory import MemoryKind, MemoryStore
from .models import TaskStatus
from .project import inspect_project
from .safety import assess_command


def _ledger() -> TaskLedger:
    return TaskLedger(load_config().database)


def _memory() -> MemoryStore:
    return MemoryStore(load_config().memory_database)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="yntkts", description="YNTKTS.exe project toolkit")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="create starter project configuration")
    sub.add_parser("doctor", help="check local configuration and capabilities")

    inspect = sub.add_parser("inspect", help="summarize a repository's structure and stack")
    inspect.add_argument("path", nargs="?", default=".")
    inspect.add_argument("--json", action="store_true", dest="as_json")
    inspect.add_argument("--max-files", type=int, default=5000)
    inspect.add_argument("--max-depth", type=int, default=8)

    impact = sub.add_parser("impact", help="find files and tests affected by changed paths")
    impact.add_argument("files", nargs="+", help="changed repository-relative file paths")
    impact.add_argument("--root", default=".")
    impact.add_argument("--json", action="store_true", dest="as_json")
    impact.add_argument("--max-files", type=int, default=10000)
    impact.add_argument("--max-depth", type=int, default=12)

    architecture = sub.add_parser(
        "architecture", help="map repository dependencies, language clusters, and cycles"
    )
    architecture.add_argument("path", nargs="?", default=".")
    architecture.add_argument("--json", action="store_true", dest="as_json")
    architecture.add_argument("--max-files", type=int, default=10000)
    architecture.add_argument("--max-depth", type=int, default=12)

    route = sub.add_parser("route", help="recommend an effort mode and execution budget")
    route.add_argument("goal")
    route.add_argument("--file", action="append", default=[])
    route.add_argument("--changed-lines", type=int)
    route.add_argument("--mode", choices=("speed", "balanced", "thorough"))
    route.add_argument("--json", action="store_true", dest="as_json")

    memory = sub.add_parser("memory", help="store and search persistent project memory")
    memory_sub = memory.add_subparsers(dest="memory_command", required=True)
    kinds = [kind.value for kind in MemoryKind]
    remember = memory_sub.add_parser("add", help="remember a convention, decision, or fact")
    remember.add_argument("kind", choices=kinds)
    remember.add_argument("key")
    remember.add_argument("value")
    remember.add_argument("--scope", default="project")
    remember.add_argument("--tag", action="append", default=[])
    remember.add_argument("--source", default="")
    listing = memory_sub.add_parser("list", help="list saved project memories")
    listing.add_argument("--scope", default="project")
    listing.add_argument("--kind", choices=kinds)
    listing.add_argument("--limit", type=int, default=100)
    search = memory_sub.add_parser("search", help="search saved project memories")
    search.add_argument("query")
    search.add_argument("--scope", default="project")
    search.add_argument("--kind", choices=kinds)
    search.add_argument("--limit", type=int, default=100)
    forget = memory_sub.add_parser("forget", help="remove one project memory")
    forget.add_argument("kind", choices=kinds)
    forget.add_argument("key")
    forget.add_argument("--scope", default="project")

    task = sub.add_parser("task", help="manage local implementation tasks")
    task_sub = task.add_subparsers(dest="task_command", required=True)
    add = task_sub.add_parser("add", help="add a task")
    add.add_argument("title")
    add.add_argument("--depends-on", action="append", default=[])
    add.add_argument("--file", action="append", default=[])
    task_sub.add_parser("list", help="list tasks")
    events = task_sub.add_parser("events", help="show task event history")
    events.add_argument("task_id", nargs="?")
    task_sub.add_parser("recover", help="recover interrupted RUNNING tasks")
    status = task_sub.add_parser("status", help="change task status")
    status.add_argument("task_id")
    status.add_argument("status", choices=[item.value for item in TaskStatus])

    safety = sub.add_parser("assess", help="classify a command's likely risk")
    safety.add_argument("command", nargs=argparse.REMAINDER)
    return parser


def _print_memories(entries) -> None:
    for entry in entries:
        tags = f" [{', '.join(entry.tags)}]" if entry.tags else ""
        print(f"{entry.id} [{entry.kind.value}] {entry.key}: {entry.value}{tags}")
        if entry.source:
            print(f"  source: {entry.source}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "init":
        directory = Path(".yntkts")
        directory.mkdir(exist_ok=True)
        config = directory / "config.toml"
        if config.exists():
            print(f"Kept existing {config}")
        else:
            config.write_text(
                '[yntkts]\nmode = "balanced"\nmax_workers = 3\n'
                'database = ".yntkts/tasks.sqlite3"\n'
                'memory_database = ".yntkts/memory.sqlite3"\n',
                encoding="utf-8",
            )
            print(f"Created {config}")
        _ledger()
        _memory()
        return 0

    if args.command == "doctor":
        try:
            config = load_config()
            ledger = TaskLedger(config.database)
            memory = MemoryStore(config.memory_database)
        except (OSError, ValueError) as exc:
            print(f"Configuration error: {exc}", file=sys.stderr)
            return 1
        print(f"YNTKTS.exe {__version__}")
        print(f"Mode: {config.mode.value}")
        print(f"Configured worker limit: {config.max_workers}")
        print(f"Task ledger: {ledger.path}")
        print(f"Project memory: {memory.path}")
        print("AI subagents: unavailable until a host provider is registered")
        return 0

    if args.command == "inspect":
        try:
            profile = inspect_project(
                args.path, max_files=args.max_files, max_depth=args.max_depth
            )
        except (OSError, ValueError) as exc:
            print(f"Project inspection failed: {exc}", file=sys.stderr)
            return 1
        if args.as_json:
            print(json.dumps(profile.to_dict(), indent=2))
        else:
            print(f"Project: {profile.root}")
            print(f"Files scanned: {profile.files_scanned}"
                  + (" (scan limit reached)" if profile.truncated else ""))
            print(f"Languages: {', '.join(profile.languages) or 'not detected'}")
            print(f"Ecosystems: {', '.join(profile.ecosystems) or 'not detected'}")
            print(f"Frameworks: {', '.join(profile.frameworks) or 'not detected'}")
            print(f"Package managers: {', '.join(profile.package_managers) or 'not detected'}")
            print(f"Manifests: {', '.join(profile.manifests) or 'none found'}")
        return 0

    if args.command == "impact":
        try:
            report = analyze_impact(
                args.root, args.files, max_files=args.max_files, max_depth=args.max_depth
            )
        except (OSError, ValueError) as exc:
            print(f"Impact analysis failed: {exc}", file=sys.stderr)
            return 1
        if args.as_json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            print(f"Changed: {', '.join(report.changed_files) or 'none'}")
            print(f"Impacted: {', '.join(report.impacted_files) or 'not detected'}")
            print(f"Recommended tests: {', '.join(report.recommended_tests) or 'not detected'}")
            print(f"Related manifests: {', '.join(report.related_manifests) or 'none'}")
            print(f"Languages analyzed: {', '.join(report.languages_analyzed) or 'none'}")
            if report.unsupported_files:
                print(f"Unsupported source files: {', '.join(report.unsupported_files)}")
            if report.unresolved_files:
                print(f"Unresolved paths: {', '.join(report.unresolved_files)}")
            print(f"Files scanned: {report.files_scanned}"
                  + (" (scan limit reached)" if report.truncated else ""))
        return 0

    if args.command == "architecture":
        try:
            graph = build_architecture_graph(
                args.path, max_files=args.max_files, max_depth=args.max_depth
            )
        except (OSError, ValueError) as exc:
            print(f"Architecture analysis failed: {exc}", file=sys.stderr)
            return 1
        if args.as_json:
            print(json.dumps(graph.to_dict(), indent=2))
        else:
            print(f"Project: {graph.root}")
            print(f"Files: {len(graph.nodes)} nodes, {len(graph.edges)} dependency edges")
            print("Language clusters:")
            for language, paths in graph.clusters.items():
                print(f"  {language}: {len(paths)} files")
            print(f"Cycles: {len(graph.cycles)}")
            for cycle in graph.cycles:
                print("  " + " -> ".join(cycle))
            print("Architecture hubs: " + (", ".join(graph.hubs) or "none detected"))
            print(f"Orphan files: {len(graph.orphans)}")
            if graph.truncated:
                print("WARNING: scan truncated; graph is incomplete.")
        return 0

    if args.command == "route":
        try:
            decision = choose_effort(
                args.goal,
                args.file,
                changed_lines=args.changed_lines,
                requested_mode=args.mode,
            )
        except ValueError as exc:
            print(f"Effort routing failed: {exc}", file=sys.stderr)
            return 1
        if args.as_json:
            print(json.dumps(decision.to_dict(), indent=2))
        else:
            print(f"Recommended mode: {decision.mode.value}")
            print(f"Risk: {decision.risk.value}")
            print(f"Complexity score: {decision.complexity_score}")
            print("Reasons: " + "; ".join(decision.reasons))
            print(
                "Budget: "
                f"{decision.budget.max_workers} workers, "
                f"{decision.budget.max_tasks} tasks, "
                f"{decision.budget.max_files} files, "
                f"{decision.budget.max_attempts} attempts, "
                f"{decision.budget.max_context_items} memory context items"
            )
        return 0

    if args.command == "memory":
        store = _memory()
        try:
            if args.memory_command == "add":
                entry = store.remember(
                    MemoryKind(args.kind), args.key, args.value,
                    scope=args.scope, tags=tuple(args.tag), source=args.source,
                )
                print(f"Remembered {entry.id}: [{entry.kind.value}] {entry.key}")
            elif args.memory_command == "list":
                kind = MemoryKind(args.kind) if args.kind else None
                _print_memories(store.list(scope=args.scope, kind=kind, limit=args.limit))
            elif args.memory_command == "search":
                kind = MemoryKind(args.kind) if args.kind else None
                _print_memories(
                    store.search(args.query, scope=args.scope, kind=kind, limit=args.limit)
                )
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
            for task in ledger.list():
                print(f"{task.id} [{task.status.value}] {task.title}")
                if task.dependencies:
                    print(f"  depends on: {', '.join(task.dependencies)}")
                if task.files:
                    print(f"  files: {', '.join(task.files)}")
        elif args.task_command == "events":
            for event in ledger.events(args.task_id):
                print(
                    f"{event['created_at']} {event['task_id']} "
                    f"{event['event']}: {event['detail']}"
                )
        elif args.task_command == "recover":
            recovered = ledger.recover_interrupted()
            if recovered:
                print(f"Recovered {len(recovered)} task(s): {', '.join(recovered)}")
            else:
                print("No interrupted RUNNING tasks found.")
            print("Only use recovery after confirming the original runner has stopped.")
        else:
            ledger.set_status(args.task_id, TaskStatus(args.status))
            print(f"Updated {args.task_id}: {args.status}")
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
