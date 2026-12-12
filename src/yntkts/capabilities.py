"""Explicit capability registry for host-provided adapters.

Capabilities are registered by the host. YNTKTS never guesses that a tool exists
from a runtime name, environment variable, or instruction file.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any


class Capability(StrEnum):
    FILESYSTEM = "filesystem"
    TERMINAL = "terminal"
    GIT = "git"
    TEST_RUNNER = "test_runner"
    SUBAGENTS = "subagents"
    BROWSER = "browser"
    WEB = "web"


class CapabilityUnavailable(RuntimeError):
    """Raised when a requested host capability has not been registered."""


class CapabilityRegistry:
    def __init__(self) -> None:
        self._adapters: dict[Capability, Any] = {}

    def register(
        self, capability: Capability, adapter: Any, *, replace: bool = False
    ) -> None:
        if adapter is None:
            raise ValueError("adapter cannot be None")
        if capability in self._adapters and not replace:
            raise ValueError(f"adapter already registered for {capability.value}")
        self._adapters[capability] = adapter

    def supports(self, capability: Capability) -> bool:
        return capability in self._adapters

    def require(self, capability: Capability) -> Any:
        try:
            return self._adapters[capability]
        except KeyError as exc:
            raise CapabilityUnavailable(
                f"host capability is unavailable: {capability.value}"
            ) from exc

    def available(self) -> tuple[Capability, ...]:
        return tuple(sorted(self._adapters, key=lambda item: item.value))

    def snapshot(self) -> dict[str, bool]:
        return {capability.value: self.supports(capability) for capability in Capability}
