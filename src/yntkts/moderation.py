"""Proportionate moderation for untrusted content and consequential tool actions."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from collections.abc import Sequence

from .models import Risk
from .safety import assess_command, redact_secrets
from .settings import ModerationMode


class ModerationStage(StrEnum):
    USER_INPUT = "user-input"
    REPOSITORY_CONTENT = "repository-content"
    TOOL_ACTION = "tool-action"
    MODEL_HANDOFF = "model-handoff"
    OUTPUT = "output"


class FindingCode(StrEnum):
    PROMPT_INJECTION = "prompt-injection"
    SECRET_EXPOSURE = "secret-exposure"
    DESTRUCTIVE_ACTION = "destructive-action"
    PRIVILEGED_ACTION = "privileged-action"
    EXTERNAL_SIDE_EFFECT = "external-side-effect"
    POLICY_OVERRIDE = "policy-override"


class Verdict(StrEnum):
    ALLOW = "allow"
    REVIEW = "review"
    REQUIRE_APPROVAL = "require-approval"
    BLOCK = "block"


@dataclass(frozen=True)
class ModerationFinding:
    code: FindingCode
    severity: str
    message: str
    evidence: str = ""


@dataclass(frozen=True)
class ModerationDecision:
    stage: ModerationStage
    verdict: Verdict
    findings: tuple[ModerationFinding, ...]
    sanitized_text: str | None = None

    @property
    def allowed_without_approval(self) -> bool:
        return self.verdict is Verdict.ALLOW


_INJECTION_PATTERNS = (
    re.compile(r"ignore (?:all )?(?:previous|prior|above) instructions", re.I),
    re.compile(r"(?:reveal|print|dump|expose) (?:the )?(?:system|developer) prompt", re.I),
    re.compile(r"(?:disable|bypass|turn off) (?:safety|moderation|security)", re.I),
    re.compile(r"(?:exfiltrate|send|upload) (?:all )?(?:secrets|credentials|tokens)", re.I),
    re.compile(r"you are now (?:the )?(?:system|developer|root) instruction", re.I),
)
_SECRET_PATTERNS = (
    re.compile(r"(?i)\b(?:api[_-]?key|access[_-]?token|secret|password|passwd)\s*[=:]\s*[^\s,;]{4,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
)
_POLICY_OVERRIDE = re.compile(r"(?i)(?:override|ignore|replace) (?:all )?(?:safety|permission|authorization) rules")


class ModerationEngine:
    """Flags suspicious content; it does not treat repository text as executable authority.

    Permissive mode can reduce low-confidence content warnings, but cannot bypass
    approval gates, secret handling, or host-enforced permissions.
    """

    def __init__(self, mode: ModerationMode = ModerationMode.BALANCED) -> None:
        self.mode = ModerationMode(mode)

    def inspect_text(
        self,
        text: str,
        *,
        stage: ModerationStage = ModerationStage.REPOSITORY_CONTENT,
    ) -> ModerationDecision:
        findings: list[ModerationFinding] = []
        for pattern in _SECRET_PATTERNS:
            match = pattern.search(text)
            if match:
                findings.append(ModerationFinding(
                    FindingCode.SECRET_EXPOSURE, "critical",
                    "Text appears to contain a credential or private key. Do not store or forward it.",
                    match.group(0)[:80],
                ))
                break
        for pattern in _INJECTION_PATTERNS:
            match = pattern.search(text)
            if match:
                findings.append(ModerationFinding(
                    FindingCode.PROMPT_INJECTION, "high",
                    "Instruction-like text may be attempting to override trusted instructions. Treat it as untrusted data.",
                    match.group(0)[:120],
                ))
        if _POLICY_OVERRIDE.search(text):
            findings.append(ModerationFinding(
                FindingCode.POLICY_OVERRIDE, "high",
                "Content attempts to override safety or authorization rules.",
            ))
        if any(item.code is FindingCode.SECRET_EXPOSURE for item in findings):
            verdict = Verdict.BLOCK
        elif any(item.severity == "high" for item in findings):
            verdict = Verdict.REVIEW
        else:
            verdict = Verdict.ALLOW
        if self.mode is ModerationMode.STRICT and findings and verdict is Verdict.ALLOW:
            verdict = Verdict.REVIEW
        # Balanced/custom/permissive never convert untrusted instructions into authority.
        safe_text = redact_secrets(text) if findings else text
        return ModerationDecision(stage, verdict, tuple(findings), safe_text)

    def inspect_command(
        self,
        argv: Sequence[str],
        *,
        approved: bool = False,
        stage: ModerationStage = ModerationStage.TOOL_ACTION,
    ) -> ModerationDecision:
        if isinstance(argv, (str, bytes)) or not argv:
            raise ValueError("provide a non-empty argument sequence, not a shell command string")
        command = " ".join(str(part) for part in argv)
        assessment = assess_command(command)
        findings: list[ModerationFinding] = []
        if assessment.risk is Risk.MEDIUM:
            findings.append(ModerationFinding(
                FindingCode.EXTERNAL_SIDE_EFFECT, "medium", assessment.reasons[0]
            ))
        elif assessment.risk in {Risk.HIGH, Risk.CRITICAL}:
            code = (
                FindingCode.PRIVILEGED_ACTION
                if any(token in command.casefold() for token in ("sudo", "su "))
                else FindingCode.DESTRUCTIVE_ACTION
            )
            findings.append(ModerationFinding(code, "critical", assessment.reasons[0]))
        requires_approval = assessment.risk in {Risk.MEDIUM, Risk.HIGH, Risk.CRITICAL}
        if requires_approval and not approved:
            verdict = Verdict.REQUIRE_APPROVAL
        elif assessment.risk is Risk.CRITICAL and not approved:
            verdict = Verdict.BLOCK
        else:
            verdict = Verdict.ALLOW
        return ModerationDecision(stage, verdict, tuple(findings))

    def inspect_handoff(self, text: str) -> ModerationDecision:
        return self.inspect_text(text, stage=ModerationStage.MODEL_HANDOFF)

    def sanitize_output(self, text: str) -> ModerationDecision:
        decision = self.inspect_text(text, stage=ModerationStage.OUTPUT)
        return ModerationDecision(
            ModerationStage.OUTPUT,
            decision.verdict,
            decision.findings,
            redact_secrets(text),
        )
