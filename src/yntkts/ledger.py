"""SQLite task ledger with explicit connection cleanup."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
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
            connection.execute("INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?)",
                (task.id, task.title, task.status.value, json.dumps(task.dependencies),
                 json.dumps(task.files), json.dumps(task.metadata)))
        return task

    def list(self) -> list[Task]:
        with closing(self._connect()) as connection:
            rows = connection.execute("SELECT * FROM tasks ORDER BY rowid").fetchall()
        return [Task(row["id"], row["title"], TaskStatus(row["status"]),
                     tuple(json.loads(row["dependencies"])), tuple(json.loads(row["files"])),
                     json.loads(row["metadata"])) for row in rows]

    def set_status(self, task_id: str, status: TaskStatus) -> None:
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute("UPDATE tasks SET status = ? WHERE id = ?",
                                         (status.value, task_id))
            if cursor.rowcount != 1:
                raise KeyError(task_id)
