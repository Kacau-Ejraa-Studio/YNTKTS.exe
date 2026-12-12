"""Command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .config import load_config
from .ledger import TaskLedger
from .models import TaskStatus
from .project import inspect_project
from .safety import assess_command


def _ledger() -> TaskLedger:
    return TaskLedger(load_config().database)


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


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "init":
        directory = Path(".yntkts")
        directory.mkdir(exist_ok=True)
        config = directory / "config.toml"
        if config.exists():
            print(f"Kept existing {config}")
        else:
            config.write_text('[yntkts]\nmode = "balanced"\nmax_workers = 3\ndatabase = ".yntkts/tasks.sqlite3"\n', encoding="utf-8")
            print(f"Created {config}")
        _ledger()
        return 0
    if args.command == "doctor":
        try:
            config = load_config()
            ledger = TaskLedger(config.database)
        except (OSError, ValueError) as exc:
            print(f"Configuration error: {exc}", file=sys.stderr)
            return 1
        print(f"YNTKTS.exe {__version__}")
        print(f"Mode: {config.mode.value}")
        print(f"Configured worker limit: {config.max_workers}")
        print(f"Task ledger: {ledger.path}")
        print("AI subagents: not detected by the local CLI")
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
