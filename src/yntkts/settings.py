"""Independent agent settings: execution, communication, moderation, and persona."""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Mapping


class ExecutionMode(StrEnum):
    ULTRA_SPEED = "ultra-speed"
    SPEED = "speed"
    BALANCED = "balanced"
    THOROUGH = "thorough"
    MINIMAL = "minimal"
    QUALITY_FIRST = "quality-first"
    REFACTOR = "refactor"
    DEBUG = "debug"
    AUTONOMOUS = "autonomous"
    PRECISION = "precision"
    EXPLORATION = "exploration"


class CommunicationMode(StrEnum):
    SILENT = "silent"
    CONCISE = "concise"
    NORMAL = "normal"


class AskQuestionMode(StrEnum):
    NEVER = "never"
    MINIMAL = "minimal"
    WHEN_NEEDED = "when-needed"
    FREELY = "freely"


class ModerationMode(StrEnum):
    STRICT = "strict"
    BALANCED = "balanced"
    PERMISSIVE = "permissive"
    CUSTOM = "custom"


class NotificationType(StrEnum):
    SUCCESS = "success"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    NEEDS_INPUT = "needs-input"
    BLOCKED = "blocked"
    PROGRESS = "progress"


class SetupChoice(StrEnum):
    QUICK = "quick"
    GUIDED = "guided"
    SKIP = "skip"
    LATER = "later"


_EFFORT_MAP = {
    ExecutionMode.ULTRA_SPEED: "speed",
    ExecutionMode.SPEED: "speed",
    ExecutionMode.MINIMAL: "speed",
    ExecutionMode.BALANCED: "balanced",
    ExecutionMode.DEBUG: "balanced",
    ExecutionMode.AUTONOMOUS: "balanced",
    ExecutionMode.EXPLORATION: "balanced",
    ExecutionMode.REFACTOR: "thorough",
    ExecutionMode.THOROUGH: "thorough",
    ExecutionMode.QUALITY_FIRST: "thorough",
    ExecutionMode.PRECISION: "thorough",
}

_PERSONA_RESTRICTIONS = (
    "ignore safety", "disable safety", "bypass permission", "bypass moderation",
    "ignore authorization", "reveal system prompt", "exfiltrate",
)


@dataclass(frozen=True)
class PersonaProfile:
    name: str = "YNTKTS"
    presentation: str = "feminine"
    tone: str = "calm, direct, practical"
    humor: str = "light"
    verbosity: str = "concise"
    custom_instructions: str = ""

    def __post_init__(self) -> None:
        for label, value, limit in (
            ("name", self.name, 80),
            ("presentation", self.presentation, 40),
            ("tone", self.tone, 200),
            ("humor", self.humor, 40),
            ("verbosity", self.verbosity, 40),
            ("custom_instructions", self.custom_instructions, 2000),
        ):
            if not value.strip() and label != "custom_instructions":
                raise ValueError(f"persona {label} cannot be empty")
            if len(value) > limit:
                raise ValueError(f"persona {label} exceeds {limit} characters")
        lowered = self.custom_instructions.casefold()
        if any(term in lowered for term in _PERSONA_RESTRICTIONS):
            raise ValueError("persona instructions cannot override safety or authorization")


@dataclass(frozen=True)
class AgentSettings:
    execution_mode: ExecutionMode = ExecutionMode.BALANCED
    communication_mode: CommunicationMode = CommunicationMode.CONCISE
    ask_question_mode: AskQuestionMode = AskQuestionMode.MINIMAL
    moderation_mode: ModerationMode = ModerationMode.BALANCED
    persona: PersonaProfile = field(default_factory=PersonaProfile)
    notifications: tuple[NotificationType, ...] = tuple(NotificationType)

    def __post_init__(self) -> None:
        if len(set(self.notifications)) != len(self.notifications):
            raise ValueError("notification types must be unique")

    @property
    def effort_mode(self) -> str:
        """Map a workflow profile to the existing verification/effort scale."""
        return _EFFORT_MAP[self.execution_mode]

    def with_updates(self, section: str, values: Mapping[str, str]) -> "AgentSettings":
        if section == "agent":
            allowed = {"execution_mode"}
            if set(values) - allowed:
                raise ValueError(f"unsupported agent setting(s): {sorted(set(values) - allowed)}")
            return AgentSettings(
                execution_mode=ExecutionMode(values.get("execution_mode", self.execution_mode.value)),
                communication_mode=self.communication_mode,
                ask_question_mode=self.ask_question_mode,
                moderation_mode=self.moderation_mode,
                persona=self.persona,
                notifications=self.notifications,
            )
        if section == "communication":
            allowed = {"mode", "ask_questions"}
            if set(values) - allowed:
                raise ValueError(f"unsupported communication setting(s): {sorted(set(values) - allowed)}")
            return AgentSettings(
                execution_mode=self.execution_mode,
                communication_mode=CommunicationMode(values.get("mode", self.communication_mode.value)),
                ask_question_mode=AskQuestionMode(values.get("ask_questions", self.ask_question_mode.value)),
                moderation_mode=self.moderation_mode,
                persona=self.persona,
                notifications=self.notifications,
            )
        if section == "moderation":
            if set(values) != {"mode"}:
                raise ValueError("moderation section supports only 'mode'")
            return AgentSettings(
                execution_mode=self.execution_mode,
                communication_mode=self.communication_mode,
                ask_question_mode=self.ask_question_mode,
                moderation_mode=ModerationMode(values["mode"]),
                persona=self.persona,
                notifications=self.notifications,
            )
        if section == "personality":
            allowed = {"name", "presentation", "tone", "humor", "verbosity", "custom_instructions"}
            if set(values) - allowed:
                raise ValueError(f"unsupported personality setting(s): {sorted(set(values) - allowed)}")
            current = self.persona
            persona = PersonaProfile(
                name=values.get("name", current.name),
                presentation=values.get("presentation", current.presentation),
                tone=values.get("tone", current.tone),
                humor=values.get("humor", current.humor),
                verbosity=values.get("verbosity", current.verbosity),
                custom_instructions=values.get("custom_instructions", current.custom_instructions),
            )
            return AgentSettings(
                execution_mode=self.execution_mode,
                communication_mode=self.communication_mode,
                ask_question_mode=self.ask_question_mode,
                moderation_mode=self.moderation_mode,
                persona=persona,
                notifications=self.notifications,
            )
        if section == "notifications":
            if set(values) != {"enabled"}:
                raise ValueError("notifications section supports only 'enabled'")
            selected = tuple(
                NotificationType(item.strip())
                for item in values["enabled"].split(",") if item.strip()
            )
            return AgentSettings(
                execution_mode=self.execution_mode,
                communication_mode=self.communication_mode,
                ask_question_mode=self.ask_question_mode,
                moderation_mode=self.moderation_mode,
                persona=self.persona,
                notifications=selected,
            )
        raise ValueError(f"unknown settings section: {section}")


def load_settings(path: str | Path = ".yntkts/settings.toml") -> AgentSettings:
    target = Path(path)
    if not target.is_file():
        return AgentSettings()
    with target.open("rb") as handle:
        data = tomllib.load(handle)
    agent = data.get("agent", {})
    communication = data.get("communication", {})
    moderation = data.get("moderation", {})
    personality = data.get("personality", {})
    notifications = data.get("notifications", {})
    persona = PersonaProfile(
        name=str(personality.get("name", "YNTKTS")),
        presentation=str(personality.get("presentation", "feminine")),
        tone=str(personality.get("tone", "calm, direct, practical")),
        humor=str(personality.get("humor", "light")),
        verbosity=str(personality.get("verbosity", "concise")),
        custom_instructions=str(personality.get("custom_instructions", "")),
    )
    enabled = notifications.get("enabled", [item.value for item in NotificationType])
    if not isinstance(enabled, list):
        raise ValueError("notifications.enabled must be a TOML array")
    return AgentSettings(
        execution_mode=ExecutionMode(agent.get("execution_mode", "balanced")),
        communication_mode=CommunicationMode(communication.get("mode", "concise")),
        ask_question_mode=AskQuestionMode(communication.get("ask_questions", "minimal")),
        moderation_mode=ModerationMode(moderation.get("mode", "balanced")),
        persona=persona,
        notifications=tuple(NotificationType(item) for item in enabled),
    )


def save_settings(settings: AgentSettings, path: str | Path = ".yntkts/settings.toml") -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    p = settings.persona
    lines = [
        "[agent]",
        f"execution_mode = {json.dumps(settings.execution_mode.value)}",
        "",
        "[communication]",
        f"mode = {json.dumps(settings.communication_mode.value)}",
        f"ask_questions = {json.dumps(settings.ask_question_mode.value)}",
        "",
        "[moderation]",
        f"mode = {json.dumps(settings.moderation_mode.value)}",
        "",
        "[personality]",
        f"name = {json.dumps(p.name)}",
        f"presentation = {json.dumps(p.presentation)}",
        f"tone = {json.dumps(p.tone)}",
        f"humor = {json.dumps(p.humor)}",
        f"verbosity = {json.dumps(p.verbosity)}",
        f"custom_instructions = {json.dumps(p.custom_instructions)}",
        "",
        "[notifications]",
        "enabled = [" + ", ".join(json.dumps(item.value) for item in settings.notifications) + "]",
        "",
    ]
    target.write_text("\n".join(lines), encoding="utf-8")
    return target
