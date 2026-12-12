"""Unified YNTKTS agent facade over independent engines."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .agent import AgentOrchestrator
from .capabilities import CapabilityRegistry
from .context import ContextManager
from .continuity import TaskContinuity
from .handoff import HandoffBuilder
from .intelligence import RequestAnalysis, analyze_request
from .ledger import TaskLedger
from .memory import MemoryStore
from .moderation import ModerationEngine
from .notifications import NotificationEngine, NotificationSink
from .personality import PersonalityEngine
from .questioning import QuestionPolicy
from .settings import AgentSettings, load_settings


@dataclass
class YNTKTSAgent:
    root: Path
    settings: AgentSettings
    capabilities: CapabilityRegistry
    ledger: TaskLedger
    memory: MemoryStore
    context: ContextManager
    moderation: ModerationEngine
    personality: PersonalityEngine
    continuity: TaskContinuity
    handoff: HandoffBuilder
    notifications: NotificationEngine
    questions: QuestionPolicy

    @classmethod
    def open(
        cls,
        root: str | Path = ".",
        *,
        settings: AgentSettings | None = None,
        capabilities: CapabilityRegistry | None = None,
        notification_sink: NotificationSink | None = None,
    ) -> "YNTKTSAgent":
        project = Path(root).resolve()
        config_dir = project / ".yntkts"
        config_dir.mkdir(parents=True, exist_ok=True)
        selected = settings or load_settings(config_dir / "settings.toml")
        registry = capabilities or CapabilityRegistry()
        ledger = TaskLedger(config_dir / "tasks.sqlite3")
        memory = MemoryStore(config_dir / "memory.sqlite3")
        moderation = ModerationEngine(selected.moderation_mode)
        return cls(
            project, selected, registry, ledger, memory,
            ContextManager(project), moderation,
            PersonalityEngine.from_settings(selected),
            TaskContinuity(ledger), HandoffBuilder(moderation),
            NotificationEngine(selected, notification_sink),
            QuestionPolicy(selected.ask_question_mode),
        )

    def analyze(self, prompt: str) -> RequestAnalysis:
        return analyze_request(prompt)

    def system_guidance(self) -> str:
        return self.personality.instructions(self.settings.communication_mode)

    def pending_work(self) -> tuple[str, ...]:
        return self.continuity.pending_summary()

    def sync_state(self) -> Path:
        """Refresh the current-state snapshot from the durable ledger."""
        snapshot = self.continuity.snapshot()
        lines = [
            "# Current State",
            "",
            f"- Updated: {datetime.now(timezone.utc).isoformat()}",
            f"- Project: {self.root.name}",
            "",
        ]
        for label in ("active", "pending", "paused", "blocked", "failed", "completed", "cancelled"):
            entries = snapshot[label]
            lines.extend((f"## {label.title()} ({len(entries)})", ""))
            if entries:
                lines.extend(f"- {item['id']}: {item['title']}" for item in entries)
            else:
                lines.append("- None")
            lines.append("")
        return self.context.update("STATE.md", "\n".join(lines))

    def record_delivery(self, summary: str, *, evidence: tuple[str, ...] = (), risks: tuple[str, ...] = ()) -> Path:
        """Append a concise, evidence-bearing delivery record."""
        if not summary.strip():
            raise ValueError("delivery summary cannot be empty")
        lines = [
            f"## {datetime.now(timezone.utc).date().isoformat()}",
            "",
            summary.strip(),
            "",
            "Evidence:",
            *([f"- {item}" for item in evidence] or ["- Not supplied"]),
            "",
            "Remaining risks:",
            *([f"- {item}" for item in risks] or ["- None reported"]),
        ]
        target = self.context.update("HISTORY.md", "\n".join(lines), append=True)
        self.sync_state()
        return target

    def status(self) -> dict[str, object]:
        return {
            "root": str(self.root),
            "execution_mode": self.settings.execution_mode.value,
            "effort_mode": self.settings.effort_mode,
            "communication_mode": self.settings.communication_mode.value,
            "ask_question_mode": self.settings.ask_question_mode.value,
            "moderation_mode": self.settings.moderation_mode.value,
            "capabilities": self.capabilities.snapshot(),
            "pending_work": list(self.pending_work()),
            "context_files": list(self.context.read().keys()),
        }

    def setup(self, choice="quick"):
        result = self.context.setup(choice)
        if not result.deferred:
            self.sync_state()
        return result

    def change_applier(self, **limits):
        """Create an approval-gated text change applier scoped to this project."""
        from .changeset import ChangeSetApplier
        return ChangeSetApplier(self.root, **limits)

    def orchestrator(self, *, max_workers: int = 3) -> AgentOrchestrator:
        return AgentOrchestrator(
            self.capabilities,
            max_workers=max_workers,
            memory=self.memory,
        )
