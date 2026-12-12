"""Deterministic request normalization without semantic requirement loss."""

from __future__ import annotations

import re
from dataclasses import dataclass


_PATH = re.compile(r"(?<![\w.-])(?:[\w.-]+/)+[\w.-]+")
_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+(.+)$")


@dataclass(frozen=True)
class RequestAnalysis:
    original: str
    normalized: str
    goal: str
    file_scope: tuple[str, ...]
    acceptance_criteria: tuple[str, ...]
    constraints: tuple[str, ...]
    warnings: tuple[str, ...] = ()


def analyze_request(prompt: str) -> RequestAnalysis:
    """Normalize whitespace and extract visible structure; never paraphrase away intent."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("request cannot be empty")
    normalized = "\n".join(line.strip() for line in prompt.replace("\r\n", "\n").splitlines()).strip()
    normalized = re.sub(r"[ \t]{2,}", " ", normalized)
    lines = normalized.splitlines()
    goal = next((line for line in lines if line.strip()), normalized)
    paths = tuple(dict.fromkeys(_PATH.findall(normalized)))
    bullets: list[str] = []
    for line in lines:
        match = _BULLET.match(line)
        if match:
            bullets.append(match.group(1).strip())
    constraints: list[str] = []
    for line in lines:
        lowered = line.casefold()
        if any(term in lowered for term in (
            "must ", "must not", "jangan", "tanpa ", "without ", "keep ", "preserve ",
            "do not ", "never ", "only ", "wajib", "harus ",
        )):
            constraints.append(line)
    warnings: list[str] = []
    if len(normalized) > 20_000:
        warnings.append("Long request: preserve the complete original and retrieve context selectively.")
    if not bullets:
        warnings.append("No explicit acceptance checklist found; derive observable checks before implementation.")
    return RequestAnalysis(
        original=prompt,
        normalized=normalized,
        goal=goal,
        file_scope=paths,
        acceptance_criteria=tuple(dict.fromkeys(bullets)),
        constraints=tuple(dict.fromkeys(constraints)),
        warnings=tuple(warnings),
    )
