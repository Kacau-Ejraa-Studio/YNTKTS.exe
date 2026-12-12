# Subagent provider contract

YNTKTS includes a provider-neutral orchestration interface. It does not ship an AI model client or create agents on its own. A host must provide an implementation and register it as `Capability.SUBAGENTS`.

## Minimal provider

```python
from yntkts.agent import AgentRequest, AgentResponse, AgentOrchestrator
from yntkts.capabilities import Capability, CapabilityRegistry
from yntkts.models import Task

class MyHostProvider:
    name = "my-host-agent-runtime"

    def invoke(self, request: AgentRequest) -> AgentResponse:
        # Call the host's actual agent/subagent API here.
        # Apply the host's own approval prompts, permissions, deadlines,
        # cancellation, and tool-level write restrictions.
        result = call_host_agent(
            prompt=request.goal,
            role=request.role.value,
            context=request.context,
            acceptance=request.acceptance_criteria,
            writable_paths=request.allowed_files,
        )
        return AgentResponse(
            task_id=request.task_id,
            success=result.success,
            summary=result.summary,
            changed_files=tuple(result.changed_files),
            tests_run=tuple(result.tests_run),
            error=result.error,
        )

registry = CapabilityRegistry()
registry.register(Capability.SUBAGENTS, MyHostProvider())

tasks = [
    Task(
        id="backend",
        title="Implement backend handler",
        files=("src/backend/handler.py", "tests/test_handler.py"),
        metadata={
            "role": "implement",
            "acceptance_criteria": "Handle invalid input\nPreserve response schema",
        },
    )
]
report = AgentOrchestrator(registry, max_workers=2).run(
    tasks,
    goal="Implement the requested backend change",
)
```

`call_host_agent` above is an illustrative host function, not a YNTKTS API.

## Request contract

Each `AgentRequest` contains:
- Task ID and title.
- Goal and role: `implement`, `test`, `review`, or `research`.
- Operating mode.
- Exact declared writable file paths.
- Acceptance criteria and context lines from task metadata.

## Response validation

The orchestrator verifies:
- The provider returned an `AgentResponse`.
- The task ID matches the delegated task.
- Every reported changed file is a normalized relative path included in the task's declared `files`.
- Review and research roles report no file changes.

The scheduler handles dependency ordering, parallel independent tasks, and declared file conflicts.

## Security boundary

Response validation does not prove that an agent actually changed only those files. A provider may have direct tools or shell access outside YNTKTS. The host provider must enforce file restrictions at the actual tool boundary, apply user approvals to consequential actions, and enforce deadlines/cancellation. Never treat the reported file list as a sandbox.

No provider is registered by default. Attempting to orchestrate without one raises `CapabilityUnavailable`, rather than silently substituting local threads or pretending an AI swarm ran.
