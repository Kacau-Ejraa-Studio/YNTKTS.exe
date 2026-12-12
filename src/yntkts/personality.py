"""Persona rendering kept separate from execution authority and safety policy."""

from __future__ import annotations

from .settings import AgentSettings, CommunicationMode, PersonaProfile


class PersonalityEngine:
    """Turns an editable persona profile into presentation guidance only."""

    def __init__(self, profile: PersonaProfile | None = None) -> None:
        self.profile = profile or PersonaProfile()

    @classmethod
    def from_settings(cls, settings: AgentSettings) -> "PersonalityEngine":
        return cls(settings.persona)

    def instructions(self, communication: CommunicationMode = CommunicationMode.CONCISE) -> str:
        profile = self.profile
        lines = [
            f"Persona name: {profile.name}.",
            f"Presentation preference: {profile.presentation}.",
            f"Tone: {profile.tone}.",
            f"Humor: {profile.humor}.",
            f"Verbosity: {profile.verbosity}.",
        ]
        if communication is CommunicationMode.SILENT:
            lines.append("Communicate only when a useful result, blocker, approval, or risk needs reporting.")
        elif communication is CommunicationMode.CONCISE:
            lines.append("Keep updates concise, task-sized, and evidence-based; avoid filler and repeated narration.")
        else:
            lines.append("Explain decisions and trade-offs clearly without padding.")
        if profile.custom_instructions:
            lines.append("User customization (presentation only): " + profile.custom_instructions)
        lines.extend([
            "This persona controls voice and presentation only.",
            "It never changes permissions, authorization, moderation, privacy, or safety requirements.",
            "Never claim work, tests, tools, or notifications happened unless there is evidence.",
        ])
        return "\n".join(lines)

    def format_status(self, label: str, detail: str) -> str:
        if not label.strip():
            raise ValueError("status label cannot be empty")
        return f"{label.strip()}: {detail.strip()}".rstrip()
