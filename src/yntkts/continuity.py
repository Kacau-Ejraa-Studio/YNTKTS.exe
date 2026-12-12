"""Task continuity: preserve, pause, resume, supersede, and report prior work."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .ledger import TaskLedger
from .models import TaskStatus


class TaskRelation(StrEnum):
    ADD = "add"
    REPRIORITIZE = "reprioritize"
    REPLACE = "replace"
    CANCEL = "cancel"
    PAUSE = "pause"
    RESUME = "resume"


@dataclass(frozen=True)
class TaskContinuity:
    ledger: TaskLedger

    def relate(
        self,
        task_id: str,
        relation: TaskRelation,
        *,
        detail: str = "",
        replacement_task_id: str | None = None,
    ) -> None:
        tasks = {task.id: task for task in self.ledger.list()}
        if task_id not in tasks:
            raise KeyError(task_id)
        if replacement_task_id is not None and replacement_task_id not in tasks:
            raise KeyError(replacement_task_id)
        task = tasks[task_id]
        if relation is TaskRelation.PAUSE:
            if task.status not in {TaskStatus.PENDING, TaskStatus.RUNNING}:
                raise ValueError("only pending or running tasks can be paused")
            self.ledger.set_status(task_id, TaskStatus.PAUSED)
        elif relation is TaskRelation.RESUME:
            if task.status is not TaskStatus.PAUSED:
                raise ValueError("only paused tasks can be resumed")
            self.ledger.set_status(task_id, TaskStatus.PENDING)
        elif relation is TaskRelation.CANCEL:
            if task.status in {TaskStatus.DONE, TaskStatus.CANCELLED}:
                raise ValueError("completed or cancelled tasks cannot be cancelled again")
            self.ledger.set_status(task_id, TaskStatus.CANCELLED)
        elif relation is TaskRelation.REPLACE:
            if replacement_task_id is None or replacement_task_id == task_id:
                raise ValueError("replace requires a different replacement_task_id")
            if task.status in {TaskStatus.DONE, TaskStatus.CANCELLED}:
                raise ValueError("completed or cancelled tasks cannot be replaced")
            self.ledger.set_status(task_id, TaskStatus.CANCELLED)
        elif relation not in {TaskRelation.ADD, TaskRelation.REPRIORITIZE}:
            raise ValueError(f"unsupported task relation: {relation.value}")
        suffix = f"; replacement={replacement_task_id}" if replacement_task_id else ""
        self.ledger.record_event(
            task_id, f"relation:{relation.value}", (detail.strip() + suffix).strip("; ")
        )
        if replacement_task_id:
            self.ledger.record_event(replacement_task_id, "replaces_task", task_id)

    def snapshot(self) -> dict[str, list[dict[str, str]]]:
        grouped: dict[str, list[dict[str, str]]] = {
            "active": [], "pending": [], "paused": [], "blocked": [],
            "completed": [], "cancelled": [], "failed": [],
        }
        labels = {
            TaskStatus.RUNNING: "active",
            TaskStatus.PENDING: "pending",
            TaskStatus.PAUSED: "paused",
            TaskStatus.BLOCKED: "blocked",
            TaskStatus.DONE: "completed",
            TaskStatus.CANCELLED: "cancelled",
            TaskStatus.FAILED: "failed",
        }
        events = self.ledger.events()
        latest: dict[str, str] = {}
        for event in events:
            if event["event"].startswith("relation:"):
                latest[event["task_id"]] = event["detail"]
        for task in self.ledger.list():
            item = {"id": task.id, "title": task.title, "status": task.status.value}
            if task.id in latest:
                item["last_relation"] = latest[task.id]
            grouped[labels[task.status]].append(item)
        return grouped

    def pending_summary(self) -> tuple[str, ...]:
        snapshot = self.snapshot()
        return tuple(
            f"{item['id']}: {item['title']} [{item['status']}]"
            for group in ("active", "pending", "paused", "blocked", "failed")
            for item in snapshot[group]
        )
