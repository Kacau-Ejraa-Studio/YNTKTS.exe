"""Dependency-aware scheduler for worker callables supplied by the host."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from collections.abc import Iterable

from .models import Task, Worker, WorkerResult


class Scheduler:
    """Schedules local worker functions; it does not spawn AI agents."""

    def __init__(self, max_workers: int = 3) -> None:
        if not 1 <= max_workers <= 16:
            raise ValueError("max_workers must be between 1 and 16")
        self.max_workers = max_workers

    @staticmethod
    def _validate(tasks: list[Task]) -> None:
        ids = {task.id for task in tasks}
        if len(ids) != len(tasks):
            raise ValueError("task IDs must be unique")
        for task in tasks:
            missing = set(task.dependencies) - ids
            if missing:
                raise ValueError(f"{task.id} has unknown dependencies: {sorted(missing)}")
            if task.id in task.dependencies:
                raise ValueError("a task cannot depend on itself")

    @staticmethod
    def _batch(ready: list[Task], limit: int) -> list[Task]:
        selected: list[Task] = []
        claimed: set[str] = set()
        for task in ready:
            files = set(task.files)
            if files.isdisjoint(claimed):
                selected.append(task)
                claimed.update(files)
            if len(selected) >= limit:
                break
        return selected

    def run(
        self,
        tasks: list[Task],
        worker: Worker,
        *,
        completed: Iterable[str] = (),
        failed: Iterable[str] = (),
    ) -> list[WorkerResult]:
        self._validate(tasks)
        order = [task.id for task in tasks]
        all_ids = set(order)
        completed_ids, failed_ids = set(completed), set(failed)
        unknown = (completed_ids | failed_ids) - all_ids
        if unknown:
            raise ValueError(f"initial task state contains unknown IDs: {sorted(unknown)}")
        if completed_ids & failed_ids:
            raise ValueError("a task cannot be both completed and failed")

        pending = all_ids - completed_ids - failed_ids
        results: list[WorkerResult] = []
        while pending:
            ready = [
                task for task in tasks
                if task.id in pending
                and set(task.dependencies) <= completed_ids
                and not (set(task.dependencies) & failed_ids)
            ]
            if not ready:
                blocked_results = [
                    WorkerResult(
                        task_id=key,
                        success=False,
                        error="blocked by failed dependency or dependency cycle",
                        blocked=True,
                        attempts=0,
                    )
                    for key in order if key in pending
                ]
                failed_ids.update(pending)
                return results + blocked_results

            batch = self._batch(ready, self.max_workers)
            with ThreadPoolExecutor(max_workers=min(self.max_workers, len(batch))) as pool:
                futures = {pool.submit(worker, task): task for task in batch}
                for future in as_completed(futures):
                    task = futures[future]
                    try:
                        result = future.result()
                        if result.task_id != task.id:
                            raise ValueError("worker returned a mismatched task_id")
                    except Exception as exc:
                        result = WorkerResult(
                            task.id, False, error=f"{type(exc).__name__}: {exc}"
                        )
                    results.append(result)
                    pending.discard(task.id)
                    (completed_ids if result.success else failed_ids).add(task.id)

        return results
