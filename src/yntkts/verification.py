"""Risk- and mode-aware verification plan runner."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .adapters import CommandApprovalRequired, CommandResult, LocalCommandAdapter
from .models import Mode


class CheckLevel(StrEnum):
    QUICK = "quick"
    STANDARD = "standard"
    DEEP = "deep"


_LEVEL_ORDER = {
    CheckLevel.QUICK: 0,
    CheckLevel.STANDARD: 1,
    CheckLevel.DEEP: 2,
}
_MODE_LIMIT = {
    Mode.SPEED: 0,
    Mode.BALANCED: 1,
    Mode.THOROUGH: 2,
}


@dataclass(frozen=True)
class VerificationCheck:
    id: str
    label: str
    args: tuple[str, ...]
    level: CheckLevel = CheckLevel.STANDARD
    required: bool = True
    approved: bool = False
    timeout: float | None = None
    affected_paths: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.label.strip():
            raise ValueError("verification check id and label cannot be empty")
        if not self.args or any(not isinstance(arg, str) or not arg for arg in self.args):
            raise ValueError("verification check args must be non-empty strings")
        if self.timeout is not None and self.timeout <= 0:
            raise ValueError("verification timeout must be positive")


@dataclass(frozen=True)
class VerificationResult:
    check_id: str
    label: str
    required: bool
    passed: bool | None
    skipped: bool = False
    returncode: int | None = None
    timed_out: bool = False
    duration_seconds: float = 0.0
    stdout: str = ""
    stderr: str = ""
    error: str | None = None


@dataclass(frozen=True)
class VerificationReport:
    mode: Mode
    results: tuple[VerificationResult, ...]

    @property
    def ok(self) -> bool:
        return not any(item.required and item.passed is False for item in self.results)

    @property
    def fully_verified(self) -> bool:
        return not any(item.required and item.skipped for item in self.results)

    @property
    def passed(self) -> int:
        return sum(item.passed is True for item in self.results)

    @property
    def failed(self) -> int:
        return sum(item.passed is False for item in self.results)

    @property
    def skipped(self) -> int:
        return sum(item.skipped for item in self.results)


def select_checks_for_impact(
    checks: list[VerificationCheck] | tuple[VerificationCheck, ...],
    impact_report: object,
) -> tuple[VerificationCheck, ...]:
    """Select path-scoped checks for a complete impact report.

    Unscoped checks always remain selected. If impact is truncated, unresolved,
    or empty, retain the full plan rather than risk omitting required coverage.
    This function only plans checks; it never executes commands.
    """
    if (
        bool(getattr(impact_report, "truncated", True))
        or bool(getattr(impact_report, "unresolved_files", ()))
    ):
        return tuple(checks)
    impacted = set(getattr(impact_report, "impacted_files", ()))
    if not impacted:
        return tuple(checks)
    return tuple(
        check for check in checks
        if not check.affected_paths or impacted.intersection(check.affected_paths)
    )


class VerificationRunner:
    """Runs selected checks serially and reports skipped coverage explicitly."""

    def __init__(
        self, command_adapter: LocalCommandAdapter, mode: Mode = Mode.BALANCED
    ) -> None:
        self.command_adapter = command_adapter
        self.mode = mode

    def run(self, checks: list[VerificationCheck]) -> VerificationReport:
        ids = [check.id for check in checks]
        if len(ids) != len(set(ids)):
            raise ValueError("verification check IDs must be unique")

        results: list[VerificationResult] = []
        for check in checks:
            if _LEVEL_ORDER[check.level] > _MODE_LIMIT[self.mode]:
                results.append(VerificationResult(
                    check_id=check.id,
                    label=check.label,
                    required=check.required,
                    passed=None,
                    skipped=True,
                    error=f"not selected in {self.mode.value} mode",
                ))
                continue

            try:
                command: CommandResult = self.command_adapter.run(
                    check.args,
                    approved=check.approved,
                    timeout=check.timeout,
                )
                passed = command.returncode == 0 and not command.timed_out
                results.append(VerificationResult(
                    check_id=check.id,
                    label=check.label,
                    required=check.required,
                    passed=passed,
                    returncode=command.returncode,
                    timed_out=command.timed_out,
                    duration_seconds=command.duration_seconds,
                    stdout=command.stdout,
                    stderr=command.stderr,
                    error=None if passed else (
                        "command timed out" if command.timed_out
                        else f"command exited with status {command.returncode}"
                    ),
                ))
            except (OSError, ValueError, CommandApprovalRequired) as exc:
                results.append(VerificationResult(
                    check_id=check.id,
                    label=check.label,
                    required=check.required,
                    passed=False,
                    error=f"{type(exc).__name__}: {exc}",
                ))

        return VerificationReport(self.mode, tuple(results))
