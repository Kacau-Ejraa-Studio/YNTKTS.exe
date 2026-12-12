"""Provider-neutral orchestration for host-supplied AI subagents."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePosixPath
import re
from typing import Protocol, runtime_checkable

from .adaptive import EffortDecision, ExecutionBudget, choose_effort
from .capabilities import Capability, CapabilityRegistry, CapabilityUnavailable
from .memory import MemoryStore
from .models import Mode, Task, WorkerResult
from .orchestrator import Scheduler


class AgentRole(StrEnum):
    IMPLEMENT = "implement"
    TEST = "test"
    REVIEW = "review"
    RESEARCH = "research"


@dataclass(frozen=True)
class AgentRequest:
    task_id: str
    title: str
    goal: str
    role: AgentRole
    mode: Mode
    allowed_files: tuple[str, ...]
    acceptance_criteria: tuple[str, ...] = ()
    context: tuple[str, ...] = ()
    budget: ExecutionBudget | None = None


@dataclass(frozen=True)
class AgentResponse:
    task_id: str
    success: bool
    summary: str = ""
    changed_files: tuple[str, ...] = ()
    tests_run: tuple[str, ...] = ()
    findings: tuple[str, ...] = ()
    error: str | None = None
    retryable: bool = False


@runtime_checkable
class AgentProvider(Protocol):
    """A host adapter that delegates a bounded request to one actual agent."""

    def invoke(self, request: AgentRequest) -> AgentResponse:
        """Run the request and return a structured result.

        Implementations must enforce their own provider permissions, deadlines,
        cancellation, and user approval UX for any consequential side effects.
        """
        ...


@dataclass(frozen=True)
class AgentOrchestrationReport:
    provider_name: str
    results: tuple[WorkerResult, ...]
    effort: EffortDecision

    @property
    def ok(self) -> bool:
        return all(result.success for result in self.results)


def _metadata_lines(value: str) -> tuple[str, ...]:
    return tuple(line.strip() for line in value.splitlines() if line.strip())


def _safe_reported_path(value: str) -> str | None:
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or any(part in {"", ".", ".."} for part in path.parts):
        return None
    return path.as_posix()


class MemoryContextAssembler:
    """Select a small, task-relevant slice of advisory project memory."""

    _STOP_WORDS = frozenset({
        "the", "and", "for", "with", "from", "that", "this", "into",
        "implement", "update", "change", "task", "file", "files",
    })

    def __init__(self, store: MemoryStore, *, scope: str = "project") -> None:
        self.store = store
        self.scope = scope

    @classmethod
    def _tokens(cls, value: str) -> set[str]:
        return {
            token for token in re.findall(r"[a-z0-9_./-]{3,}", value.lower())
            if token not in cls._STOP_WORDS
        }

    def assemble(self, query: str, *, limit: int) -> tuple[str, ...]:
        terms = self._tokens(query)
        if not terms or limit <= 0:
            return ()
        ranked: list[tuple[int, str, str]] = []
        for entry in self.store.list(scope=self.scope, limit=1000):
            searchable = " ".join((entry.key, entry.value, *entry.tags, entry.source))
            overlap = terms & self._tokens(searchable)
            if overlap:
                ranked.append((
                    len(overlap),
                    entry.updated_at,
                    f"Project memory [{entry.kind.value}/{entry.key}] (advisory): {entry.value}",
                ))
        ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return tuple(item[2] for item in ranked[:limit])


class AgentOrchestrator:
    """Use a real registered provider; never emulate subagents locally."""

    def __init__(
        self,
        capabilities: CapabilityRegistry,
        *,
        max_workers: int = 3,
        memory: MemoryStore | None = None,
        memory_scope: str = "project",
    ) -> None:
        self.capabilities = capabilities
        self.scheduler = Scheduler(max_workers=max_workers)
        self.memory_context = (
            MemoryContextAssembler(memory, scope=memory_scope) if memory else None
        )

    def run(
        self,
        tasks: list[Task],
        *,
        goal: str,
        mode: Mode | None = None,
    ) -> AgentOrchestrationReport:
        task_files = tuple(path for task in tasks for path in task.files)
        effort = choose_effort(goal, task_files, requested_mode=mode)
        if len(tasks) > effort.budget.max_tasks:
            raise ValueError(
                f"task count exceeds selected {effort.mode.value} budget "
                f"({effort.budget.max_tasks})"
            )
        if len(set(task_files)) > effort.budget.max_files:
            raise ValueError(
                f"declared file count exceeds selected {effort.mode.value} budget "
                f"({effort.budget.max_files})"
            )
        provider = self.capabilities.require(Capability.SUBAGENTS)
        invoke = getattr(provider, "invoke", None)
        if not callable(invoke):
            raise TypeError("registered subagent provider must expose invoke(request)")

        provider_name = str(getattr(provider, "name", type(provider).__name__))

        def delegate(task: Task) -> WorkerResult:
            try:
                role = AgentRole(task.metadata.get("role", AgentRole.IMPLEMENT.value))
            except ValueError:
                return WorkerResult(
                    task.id, False, error=f"unsupported agent role: {task.metadata.get('role')}"
                )

            task_goal = task.metadata.get("goal", goal)
            acceptance = _metadata_lines(task.metadata.get("acceptance_criteria", ""))
            context = list(_metadata_lines(task.metadata.get("context", "")))
            if self.memory_context is not None:
                query = " ".join((
                    task.title, task_goal, *task.files, *acceptance, *context
                ))
                context.extend(self.memory_context.assemble(
                    query, limit=effort.budget.max_context_items
                ))
            request = AgentRequest(
                task_id=task.id,
                title=task.title,
                goal=task_goal,
                role=role,
                mode=effort.mode,
                allowed_files=task.files,
                acceptance_criteria=acceptance,
                context=tuple(context),
                budget=effort.budget,
            )

            try:
                response = invoke(request)
            except Exception as exc:
                return WorkerResult(
                    task.id, False, error=f"provider error: {type(exc).__name__}: {exc}"
                )

            if not isinstance(response, AgentResponse):
                return WorkerResult(
                    task.id, False, error="provider must return an AgentResponse"
                )
            if response.task_id != task.id:
                return WorkerResult(
                    task.id, False, error="provider returned a mismatched task_id"
                )

            changed: list[str] = []
            for raw_path in response.changed_files:
                safe_path = _safe_reported_path(raw_path)
                if safe_path is None or safe_path not in task.files:
                    return WorkerResult(
                        task.id,
                        False,
                        error=f"provider reported a file outside its declared task scope: {raw_path}",
                    )
                changed.append(safe_path)

            if role in {AgentRole.REVIEW, AgentRole.RESEARCH} and changed:
                return WorkerResult(
                    task.id, False,
                    error=f"{role.value} role must not modify files",
                )

            summary_parts = [response.summary] if response.summary else []
            if response.tests_run:
                summary_parts.append("Checks: " + ", ".join(response.tests_run))
            if response.findings:
                summary_parts.append("Findings: " + " | ".join(response.findings))
            return WorkerResult(
                task_id=task.id,
                success=response.success,
                summary="\n".join(summary_parts),
                error=response.error,
                retryable=response.retryable,
            )

        scheduler = Scheduler(
            max_workers=min(self.scheduler.max_workers, effort.budget.max_workers)
        )
        results = scheduler.run(tasks, delegate)
        return AgentOrchestrationReport(provider_name, tuple(results), effort)
