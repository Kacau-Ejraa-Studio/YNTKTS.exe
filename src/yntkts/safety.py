"""Conservative command risk hints; not a sandbox or authorization boundary."""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass

from .models import Risk

_SECRET = re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|secret|password|passwd)\s*([=:])\s*([^\s,;]+)")
_HIGH = (
    re.compile(r"\brm\b.*(?:-rf|-fr)"),
    re.compile(r"\bgit\s+push\s+.*--force"),
    re.compile(r"\bgit\s+reset\s+--hard"),
    re.compile(r"\bdrop\s+(?:database|table)\b"),
    re.compile(r"\bterraform\s+destroy\b"),
    re.compile(r"\bkubectl\s+delete\b"),
    re.compile(r"\b(?:sudo|su)\b"),
)
_MEDIUM = (
    re.compile(r"\bgit\s+push\b"),
    re.compile(r"\b(?:npm|pnpm|yarn)\s+publish\b"),
    re.compile(r"\bterraform\s+apply\b"),
    re.compile(r"\bhelm\s+upgrade\b"),
    re.compile(r"\b(?:mv|rmdir)\b"),
)


@dataclass(frozen=True)
class CommandAssessment:
    command: str
    risk: Risk
    approval_recommended: bool
    reasons: tuple[str, ...]


def assess_command(command: str) -> CommandAssessment:
    try:
        normalized = " ".join(shlex.split(command, posix=False)).lower()
    except ValueError:
        normalized = command.lower()
    if any(pattern.search(normalized) for pattern in _HIGH):
        risk, reason = Risk.CRITICAL, "matches a destructive, privileged, or high-impact pattern"
    elif any(pattern.search(normalized) for pattern in _MEDIUM):
        risk, reason = Risk.HIGH, "may publish, modify remote state, or move/delete data"
    elif any(token in normalized for token in ("curl ", "wget ", "invoke-webrequest")):
        risk, reason = Risk.MEDIUM, "uses network-fetched content; inspect source and destination"
    else:
        risk, reason = Risk.LOW, "no known high-impact pattern matched"
    return CommandAssessment(command, risk, risk in {Risk.HIGH, Risk.CRITICAL}, (reason,))


def redact_secrets(text: str) -> str:
    return _SECRET.sub(lambda match: f"{match.group(1)}{match.group(2)}[REDACTED]", text)
