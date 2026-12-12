import tempfile
import unittest
from pathlib import Path

from yntkts.agent import (
    AgentOrchestrator,
    AgentRequest,
    AgentResponse,
    AgentRole,
)
from yntkts.capabilities import Capability, CapabilityRegistry, CapabilityUnavailable
from yntkts.memory import MemoryKind, MemoryStore
from yntkts.models import Mode, Task


class FakeProvider:
    name = "fake-agent-provider"

    def __init__(self, callback=None):
        self.calls = []
        self.callback = callback

    def invoke(self, request: AgentRequest) -> AgentResponse:
        self.calls.append(request)
        if self.callback:
            return self.callback(request)
        return AgentResponse(
            request.task_id,
            True,
            summary="implemented",
            changed_files=request.allowed_files[:1],
            tests_run=("unit",),
        )


class AgentOrchestratorTests(unittest.TestCase):
    def test_missing_provider_is_not_faked(self):
        registry = CapabilityRegistry()
        with self.assertRaises(CapabilityUnavailable):
            AgentOrchestrator(registry).run([Task("a", "implement")], goal="ship")

    def test_delegates_to_registered_provider_with_scope_and_context(self):
        registry = CapabilityRegistry()
        provider = FakeProvider()
        registry.register(Capability.SUBAGENTS, provider)
        task = Task(
            "task-1", "Implement service", files=("src/service.py",),
            metadata={
                "role": "implement",
                "acceptance_criteria": "returns 200\nhandles errors",
                "context": "Keep public API stable",
            },
        )

        report = AgentOrchestrator(registry).run([task], goal="Build API", mode=Mode.SPEED)

        self.assertTrue(report.ok)
        self.assertEqual(report.provider_name, "fake-agent-provider")
        request = provider.calls[0]
        self.assertEqual(request.role, AgentRole.IMPLEMENT)
        self.assertEqual(request.mode, Mode.SPEED)
        self.assertEqual(request.budget.max_attempts, 1)
        self.assertEqual(request.allowed_files, ("src/service.py",))
        self.assertEqual(request.acceptance_criteria, ("returns 200", "handles errors"))
        self.assertIn("Checks: unit", report.results[0].summary)

    def test_effort_is_selected_automatically_for_high_risk_tasks(self):
        registry = CapabilityRegistry()
        provider = FakeProvider()
        registry.register(Capability.SUBAGENTS, provider)
        task = Task("auth", "Update authentication", files=("src/auth/login.py",))

        report = AgentOrchestrator(registry).run(
            [task], goal="Update authentication flow"
        )

        self.assertEqual(report.effort.mode, Mode.THOROUGH)
        self.assertEqual(provider.calls[0].mode, Mode.THOROUGH)

    def test_relevant_project_memory_is_added_to_agent_context(self):
        with tempfile.TemporaryDirectory() as directory:
            store = MemoryStore(Path(directory) / "memory.sqlite3")
            store.remember(
                MemoryKind.CONVENTION, "api-style",
                "Keep REST response schemas stable.", tags=("api", "compatibility"),
            )
            store.remember(
                MemoryKind.NOTE, "unrelated-css",
                "Use grid layout for the landing page.", tags=("css",),
            )
            registry = CapabilityRegistry()
            provider = FakeProvider()
            registry.register(Capability.SUBAGENTS, provider)
            task = Task("api", "Implement API handler", files=("src/api.py",))

            report = AgentOrchestrator(registry, memory=store).run(
                [task], goal="Implement API handler"
            )

            self.assertTrue(report.ok)
            self.assertTrue(any("REST response schemas" in item for item in provider.calls[0].context))
            self.assertFalse(any("grid layout" in item for item in provider.calls[0].context))

    def test_provider_cannot_report_changes_outside_task_scope(self):
        registry = CapabilityRegistry()
        provider = FakeProvider(lambda req: AgentResponse(
            req.task_id, True, changed_files=("src/secret.py",)
        ))
        registry.register(Capability.SUBAGENTS, provider)
        task = Task("task-1", "Implement", files=("src/service.py",))
        report = AgentOrchestrator(registry).run([task], goal="Build")
        self.assertFalse(report.ok)
        self.assertIn("outside its declared task scope", report.results[0].error)

    def test_research_role_is_read_only(self):
        registry = CapabilityRegistry()
        provider = FakeProvider(lambda req: AgentResponse(
            req.task_id, True, changed_files=("src/service.py",)
        ))
        registry.register(Capability.SUBAGENTS, provider)
        task = Task(
            "research", "Research API", files=("src/service.py",),
            metadata={"role": "research"},
        )
        result = AgentOrchestrator(registry).run([task], goal="Research")
        self.assertFalse(result.ok)
        self.assertIn("must not modify files", result.results[0].error)

    def test_invalid_paths_are_rejected(self):
        registry = CapabilityRegistry()
        provider = FakeProvider(lambda req: AgentResponse(
            req.task_id, True, changed_files=("../outside.py",)
        ))
        registry.register(Capability.SUBAGENTS, provider)
        task = Task("task-1", "Implement", files=("../outside.py",))
        report = AgentOrchestrator(registry).run([task], goal="Build")
        self.assertFalse(report.ok)

    def test_unknown_role_fails_before_provider_invocation(self):
        registry = CapabilityRegistry()
        provider = FakeProvider()
        registry.register(Capability.SUBAGENTS, provider)
        task = Task("task-1", "Implement", metadata={"role": "wizard"})
        report = AgentOrchestrator(registry).run([task], goal="Build")
        self.assertFalse(report.ok)
        self.assertEqual(provider.calls, [])


if __name__ == "__main__":
    unittest.main()
