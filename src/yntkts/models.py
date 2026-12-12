"""Shared data models for planning and execution."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Callable


class Mode(StrEnum):
    SPEED = "speed"
    BALANCED = "balanced"
    THOROUGH = "thorough"


class Risk(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TaskStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    BLOCKED = "blocked"
    PAUSED = "paused"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    status: TaskStatus = TaskStatus.PENDING
    dependencies: tuple[str, ...] = ()
    files: tuple[str, ...] = ()
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class WorkerResult:
    task_id: str
    success: bool
    summary: str = ""
    error: str | None = None
    retryable: bool = False
    blocked: bool = False
    attempts: int = 1


Worker = Callable[[Task], WorkerResult]
