"""SQLite task ledger with event history and interrupted-run recovery."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from collections.abc import Iterable
from uuid import uuid4

from .models import Task, TaskStatus


class TaskLedger:
    def __init__(self, database: str | Path) -> None:
        self.path = Path(database)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection, connection:
            connection.execute("""CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, status TEXT NOT NULL,
                dependencies TEXT NOT NULL, files TEXT NOT NULL, metadata TEXT NOT NULL
            )""")
            connection.execute("""CREATE TABLE IF NOT EXISTS task_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL,
                event TEXT NOT NULL,
                detail TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_task_events_task_id ON task_events(task_id, id)"
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def add(self, title: str, dependencies: tuple[str, ...] = (),
            files: tuple[str, ...] = (), metadata: dict[str, str] | None = None) -> Task:
        if not title.strip():
            raise ValueError("task title cannot be empty")
        task = Task(uuid4().hex[:12], title.strip(), dependencies=dependencies,
                    files=files, metadata=metadata or {})
        with closing(self._connect()) as connection, connection:
            known = {row["id"] for row in connection.execute("SELECT id FROM tasks")}
            missing = set(dependencies) - known
            if missing:
                raise ValueError(f"unknown dependencies: {', '.join(sorted(missing))}")
            connection.execute(
                "INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?)",
                (task.id, task.title, task.status.value, json.dumps(task.dependencies),
                 json.dumps(task.files), json.dumps(task.metadata)),
            )
            connection.execute(
                "INSERT INTO task_events(task_id, event, detail) VALUES (?, ?, ?)",
                (task.id, "created", task.title),
            )
        return task

    def list(self) -> list[Task]:
        with closing(self._connect()) as connection:
            rows = connection.execute("SELECT * FROM tasks ORDER BY rowid").fetchall()
        return [
            Task(row["id"], row["title"], TaskStatus(row["status"]),
                 tuple(json.loads(row["dependencies"])), tuple(json.loads(row["files"])),
                 json.loads(row["metadata"]))
            for row in rows
        ]

    def set_status(self, task_id: str, status: TaskStatus) -> None:
        with closing(self._connect()) as connection, connection:
            row = connection.execute(
                "SELECT status FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            if row is None:
                raise KeyError(task_id)
            previous = row["status"]
            connection.execute(
                "UPDATE tasks SET status = ? WHERE id = ?", (status.value, task_id)
            )
            connection.execute(
                "INSERT INTO task_events(task_id, event, detail) VALUES (?, ?, ?)",
                (task_id, "status_changed", f"{previous} -> {status.value}"),
            )

    def record_event(self, task_id: str, event: str, detail: str = "") -> None:
        if not event.strip():
            raise ValueError("event name cannot be empty")
        with closing(self._connect()) as connection, connection:
            exists = connection.execute(
                "SELECT 1 FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            if exists is None:
                raise KeyError(task_id)
            connection.execute(
                "INSERT INTO task_events(task_id, event, detail) VALUES (?, ?, ?)",
                (task_id, event, detail),
            )

    def events(self, task_id: str | None = None) -> list[dict[str, str]]:
        with closing(self._connect()) as connection:
            if task_id is None:
                rows = connection.execute(
                    "SELECT task_id, event, detail, created_at FROM task_events ORDER BY id"
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT task_id, event, detail, created_at FROM task_events "
                    "WHERE task_id = ? ORDER BY id", (task_id,)
                ).fetchall()
        return [dict(row) for row in rows]

    def recover_interrupted(self, task_ids: Iterable[str] | None = None) -> list[str]:
        """Return selected RUNNING tasks to PENDING after confirming their runner stopped."""
        recovered: list[str] = []
        with closing(self._connect()) as connection, connection:
            if task_ids is None:
                rows = connection.execute(
                    "SELECT id FROM tasks WHERE status = ?", (TaskStatus.RUNNING.value,)
                ).fetchall()
            else:
                selected = tuple(dict.fromkeys(task_ids))
                if not selected:
                    return []
                placeholders = ",".join("?" for _ in selected)
                rows = connection.execute(
                    f"SELECT id FROM tasks WHERE status = ? AND id IN ({placeholders})",
                    (TaskStatus.RUNNING.value, *selected),
                ).fetchall()
            for row in rows:
                task_id = row["id"]
                connection.execute(
                    "UPDATE tasks SET status = ? WHERE id = ?",
                    (TaskStatus.PENDING.value, task_id),
                )
                connection.execute(
                    "INSERT INTO task_events(task_id, event, detail) VALUES (?, ?, ?)",
                    (task_id, "recovered", "RUNNING -> PENDING after interrupted execution"),
                )
                recovered.append(task_id)
        return recovered
