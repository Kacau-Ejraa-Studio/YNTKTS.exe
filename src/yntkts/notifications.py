"""Notification events with optional host-delivered sinks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol

from .settings import AgentSettings, NotificationType


@dataclass(frozen=True)
class NotificationEvent:
    kind: NotificationType
    title: str
    message: str
    created_at: str

    def __post_init__(self) -> None:
        if not self.title.strip() or not self.message.strip():
            raise ValueError("notification title and message cannot be empty")


class NotificationSink(Protocol):
    """Host adapter responsible for actual user-visible delivery."""

    def deliver(self, event: NotificationEvent) -> bool:
        """Return True only when delivery was confirmed by the host."""
        ...


@dataclass(frozen=True)
class NotificationResult:
    event: NotificationEvent
    enabled: bool
    delivered: bool
    reason: str


class NotificationEngine:
    def __init__(self, settings: AgentSettings, sink: NotificationSink | None = None) -> None:
        self.settings = settings
        self.sink = sink

    def emit(self, kind: NotificationType, title: str, message: str) -> NotificationResult:
        event = NotificationEvent(
            NotificationType(kind), title.strip(), message.strip(),
            datetime.now(timezone.utc).isoformat(),
        )
        if event.kind not in self.settings.notifications:
            return NotificationResult(event, False, False, "notification type is disabled")
        if self.sink is None:
            return NotificationResult(event, True, False, "no host notification sink is connected")
        try:
            delivered = bool(self.sink.deliver(event))
        except Exception as exc:
            return NotificationResult(
                event, True, False, f"host notification failed: {type(exc).__name__}"
            )
        return NotificationResult(
            event, True, delivered,
            "host confirmed delivery" if delivered else "host did not confirm delivery",
        )
