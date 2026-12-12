"""Deterministic task-effort routing and bounded execution budgets."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path
from typing import Iterable

from .models import Mode


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass(frozen=True)
class ExecutionBudget:
    max_workers: int
    max_tasks: int
    max_files: int
    max_attempts: int
    max_context_items: int


@dataclass(frozen=True)
class EffortDecision:
    mode: Mode
    risk: RiskLevel
    complexity_score: int
    reasons: tuple[str, ...]
    budget: ExecutionBudget

    def to_dict(self) -> dict[str, object]:
        value = asdict(self)
        value["mode"] = self.mode.value
        value["risk"] = self.risk.value
        return value


_BUDGETS = {
    Mode.SPEED: ExecutionBudget(
        max_workers=4, max_tasks=12, max_files=20, max_attempts=1,
        max_context_items=4,
    ),
    Mode.BALANCED: ExecutionBudget(
        max_workers=3, max_tasks=40, max_files=100, max_attempts=2,
        max_context_items=8,
    ),
    Mode.THOROUGH: ExecutionBudget(
        max_workers=4, max_tasks=80, max_files=500, max_attempts=2,
        max_context_items=16,
    ),
}
_MODE_RANK = {Mode.SPEED: 0, Mode.BALANCED: 1, Mode.THOROUGH: 2}

_HIGH_RISK_TERMS = re.compile(
    r"\b(auth(?:entication|orization)?|permission|access control|"
    r"payment|billing|checkout|secret|credential|crypto(?:graphy)?|"
    r"security|migration|schema change|data deletion|production deploy|"
    r"deploy to prod|privilege|tenant isolation|personal data)\b",
    re.IGNORECASE,
)
_COMPLEX_TERMS = re.compile(
    r"\b(architecture|cross[- ]cutting|rewrite|major refactor|"
    r"concurrency|parallelism|public api|breaking change|migration)\b",
    re.IGNORECASE,
)
_HIGH_RISK_PATH = re.compile(
    r"(^|/)(auth|security|permissions?|migrations?|secrets?)(/|$)|"
    r"(^|/)\.github/workflows/|(^|/)\.env($|\.)",
    re.IGNORECASE,
)


def choose_effort(
    goal: str,
    files: Iterable[str] = (),
    *,
    changed_lines: int | None = None,
    requested_mode: Mode | str | None = None,
) -> EffortDecision:
    """Choose a defensible effort level using explainable local heuristics.

    Explicit low-effort requests never lower the safety floor for high-risk work.
    This is routing guidance, not a security boundary or an AI judgment.
    """
    paths = tuple(dict.fromkeys(str(item) for item in files))
    text = str(goal or "")
    high_risk_reasons: list[str] = []
    if _HIGH_RISK_TERMS.search(text):
        high_risk_reasons.append("task description contains a high-impact risk marker")
    if any(_HIGH_RISK_PATH.search(path.replace("\\", "/")) for path in paths):
        high_risk_reasons.append("one or more paths are security- or deployment-sensitive")
    risk = RiskLevel.HIGH if high_risk_reasons else (
        RiskLevel.MEDIUM if _COMPLEX_TERMS.search(text) else RiskLevel.LOW
    )

    score = 0
    reasons = list(high_risk_reasons)
    if len(paths) >= 8:
        score += 2
        reasons.append("large file scope")
    elif len(paths) >= 3:
        score += 1
        reasons.append("multi-file change")
    languages = {
        Path(path).suffix.lower()
        for path in paths if Path(path).suffix
    }
    if len(languages) >= 3:
        score += 2
        reasons.append("polyglot change spans three or more file types")
    elif len(languages) == 2:
        score += 1
        reasons.append("change spans multiple file types")
    if changed_lines is not None:
        if changed_lines < 0:
            raise ValueError("changed_lines cannot be negative")
        if changed_lines >= 400:
            score += 2
            reasons.append("large change size")
        elif changed_lines >= 120:
            score += 1
            reasons.append("moderate change size")
    if _COMPLEX_TERMS.search(text):
        score += 1
        reasons.append("task description indicates architectural complexity")

    if risk is RiskLevel.HIGH or score >= 4:
        selected = Mode.THOROUGH
    elif risk is RiskLevel.MEDIUM or score >= 2:
        selected = Mode.BALANCED
    else:
        selected = Mode.SPEED

    if requested_mode is not None:
        requested = Mode(requested_mode)
        selected = max((selected, requested), key=lambda mode: _MODE_RANK[mode])
        if _MODE_RANK[requested] > _MODE_RANK[selected if _MODE_RANK[selected] < _MODE_RANK[requested] else requested]:
            reasons.append(f"explicit {requested.value} mode raised the effort level")
        elif _MODE_RANK[requested] < _MODE_RANK[selected]:
            reasons.append(
                f"requested {requested.value} mode could not lower the selected safety/complexity floor"
            )
    if risk is RiskLevel.HIGH and selected is not Mode.THOROUGH:
        selected = Mode.THOROUGH

    if not reasons:
        reasons.append("small, low-risk scope favors focused execution")
    return EffortDecision(
        mode=selected,
        risk=risk,
        complexity_score=score,
        reasons=tuple(reasons),
        budget=_BUDGETS[selected],
    )
