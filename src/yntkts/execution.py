"""Retry-aware task execution with persistent checkpoints and idempotency guards."""

from __future__ import annotations

from dataclasses import dataclass

from .ledger import TaskLedger
from .models import Task, TaskStatus, Worker, WorkerResult
from .orchestrator import Scheduler


@dataclass(frozen=True)
class RetryPolicy:
    """Retries require an explicit retryable result and, by default, an idempotent task marker."""

    max_attempts: int = 1
    require_idempotent: bool = True

    def __post_init__(self) -> None:
        if not 1 <= self.max_attempts <= 10:
            raise ValueError("max_attempts must be between 1 and 10")


@dataclass(frozen=True)
class ExecutionReport:
    results: tuple[WorkerResult, ...]
    completed_before_run: tuple[str, ...] = ()
    failed_before_run: tuple[str, ...] = ()
    blocked_before_run: tuple[str, ...] = ()
    paused_before_run: tuple[str, ...] = ()
    cancelled_before_run: tuple[str, ...] = ()

    @property
    def succeeded(self) -> int:
        return len(self.completed_before_run) + sum(result.success for result in self.results)

    @property
    def failed(self) -> int:
        return len(self.failed_before_run) + sum(
            not result.success and not result.blocked for result in self.results
        )

    @property
    def blocked(self) -> int:
        return len(self.blocked_before_run) + len(self.paused_before_run) + sum(
            result.blocked for result in self.results
        )

    @property
    def ok(self) -> bool:
        return self.failed == 0 and self.blocked == 0 and not self.cancelled_before_run


class ExecutionEngine:
    """Runs a task graph and records lifecycle events when a ledger is supplied."""

    def __init__(
        self,
        scheduler: Scheduler | None = None,
        ledger: TaskLedger | None = None,
        retry_policy: RetryPolicy | None = None,
    ) -> None:
        self.scheduler = scheduler or Scheduler()
        self.ledger = ledger
        self.retry_policy = retry_policy or RetryPolicy()

    def run(self, tasks: list[Task], worker: Worker) -> ExecutionReport:
        self.scheduler._validate(tasks)
        completed_before: set[str] = set()
        failed_before: set[str] = set()
        blocked_before: set[str] = set()
        paused_before: set[str] = set()
        cancelled_before: set[str] = set()

        if self.ledger is not None:
            stored = {task.id: task for task in self.ledger.list()}
            requested = {task.id for task in tasks}
            missing = requested - stored.keys()
            if missing:
                raise ValueError(f"tasks are missing from the ledger: {', '.join(sorted(missing))}")
            running = sorted(
                task_id for task_id in requested
                if stored[task_id].status == TaskStatus.RUNNING
            )
            if running:
                raise RuntimeError(
                    "interrupted RUNNING tasks must be recovered explicitly with "
                    f"TaskLedger.recover_interrupted(): {', '.join(running)}"
                )
            completed_before = {key for key in requested if stored[key].status == TaskStatus.DONE}
            failed_before = {key for key in requested if stored[key].status == TaskStatus.FAILED}
            blocked_before = {key for key in requested if stored[key].status == TaskStatus.BLOCKED}
            paused_before = {key for key in requested if stored[key].status == TaskStatus.PAUSED}
            cancelled_before = {key for key in requested if stored[key].status == TaskStatus.CANCELLED}

        def execute(task: Task) -> WorkerResult:
            attempts = 0
            while True:
                attempts += 1
                if self.ledger is not None:
                    self.ledger.set_status(task.id, TaskStatus.RUNNING)
                    self.ledger.record_event(
                        task.id, "attempt_started",
                        f"attempt {attempts}/{self.retry_policy.max_attempts}",
                    )
                try:
                    result = worker(task)
                    if result.task_id != task.id:
                        result = WorkerResult(
                            task.id, False,
                            error=f"worker returned mismatched task_id {result.task_id!r}",
                            attempts=attempts,
                        )
                    else:
                        result = WorkerResult(
                            task_id=task.id,
                            success=result.success,
                            summary=result.summary,
                            error=result.error,
                            retryable=result.retryable,
                            blocked=result.blocked,
                            attempts=attempts,
                        )
                except Exception as exc:
                    result = WorkerResult(
                        task.id, False, error=f"{type(exc).__name__}: {exc}",
                        attempts=attempts,
                    )

                if self.ledger is not None:
                    detail = result.summary if result.success else (result.error or "unspecified failure")
                    self.ledger.record_event(
                        task.id, "attempt_finished",
                        f"attempt={attempts}; success={result.success}; {detail}",
                    )

                retry_candidate = (
                    not result.success
                    and result.retryable
                    and attempts < self.retry_policy.max_attempts
                )
                marked_idempotent = task.metadata.get("idempotent", "").strip().lower() in {
                    "1", "true", "yes",
                }
                retry = retry_candidate and (
                    marked_idempotent or not self.retry_policy.require_idempotent
                )
                if retry_candidate and not retry and self.ledger is not None:
                    self.ledger.record_event(
                        task.id, "retry_suppressed",
                        "task is not explicitly marked idempotent",
                    )
                if not retry:
                    return result
                if self.ledger is not None:
                    self.ledger.record_event(task.id, "retry_scheduled", f"retrying after attempt {attempts}")

        already_inactive = (
            completed_before | failed_before | blocked_before | paused_before | cancelled_before
        )
        results = self.scheduler.run(
            tasks, execute,
            completed=completed_before,
            failed=failed_before | blocked_before | paused_before | cancelled_before,
        )
        if self.ledger is not None:
            for result in results:
                status = (
                    TaskStatus.DONE if result.success
                    else TaskStatus.BLOCKED if result.blocked
                    else TaskStatus.FAILED
                )
                self.ledger.set_status(result.task_id, status)
                self.ledger.record_event(
                    result.task_id, "task_finished",
                    f"status={status.value}; attempts={result.attempts}",
                )

        return ExecutionReport(
            tuple(results),
            tuple(sorted(completed_before)),
            tuple(sorted(failed_before)),
            tuple(sorted(blocked_before)),
            tuple(sorted(paused_before)),
            tuple(sorted(cancelled_before)),
        )
