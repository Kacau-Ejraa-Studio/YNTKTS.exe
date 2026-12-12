"""Scoped local filesystem and terminal adapters."""

from __future__ import annotations

import os
import shlex
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from .models import Risk
from .safety import assess_command, redact_secrets


class WorkspaceViolation(PermissionError):
    """Raised when a path resolves outside the configured workspace."""


class CommandApprovalRequired(PermissionError):
    """Raised when a command needs explicit approval before execution."""


@dataclass(frozen=True)
class CommandResult:
    args: tuple[str, ...]
    returncode: int | None
    stdout: str
    stderr: str
    duration_seconds: float
    timed_out: bool = False


class WorkspaceFiles:
    """Read/write text files while preventing path traversal outside one root."""

    def __init__(
        self,
        root: str | Path,
        *,
        ignored_dirs: tuple[str, ...] = (
            ".git", ".venv", "venv", "node_modules", "__pycache__", ".yntkts"
        ),
    ) -> None:
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise NotADirectoryError(self.root)
        self.ignored_dirs = frozenset(ignored_dirs)

    def _resolve(self, relative_path: str | Path) -> Path:
        candidate = Path(relative_path)
        if candidate.is_absolute():
            raise WorkspaceViolation("absolute paths are not accepted")
        resolved = (self.root / candidate).resolve()
        if not resolved.is_relative_to(self.root):
            raise WorkspaceViolation("path resolves outside the configured workspace")
        return resolved

    def read_text(self, relative_path: str | Path, encoding: str = "utf-8") -> str:
        return self._resolve(relative_path).read_text(encoding=encoding)

    def write_text(
        self, relative_path: str | Path, content: str, encoding: str = "utf-8"
    ) -> Path:
        target = self._resolve(relative_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding=encoding)
        return target

    def list_files(self, relative_path: str | Path = ".") -> tuple[str, ...]:
        directory = self._resolve(relative_path)
        if not directory.is_dir():
            raise NotADirectoryError(directory)
        files: list[str] = []
        for current, directories, names in os.walk(directory, followlinks=False):
            current_path = Path(current)
            directories[:] = [
                name for name in directories
                if name not in self.ignored_dirs
                and (current_path / name).resolve().is_relative_to(self.root)
            ]
            for name in names:
                item = current_path / name
                try:
                    resolved = item.resolve()
                    if resolved.is_relative_to(self.root) and resolved.is_file():
                        files.append(item.relative_to(self.root).as_posix())
                except OSError:
                    continue
        return tuple(sorted(files))


class LocalCommandAdapter:
    """Run argv directly (never through a shell) inside the configured workspace.

    Medium, high, and critical risk commands require approved=True. This is an
    approval gate, not a complete sandbox; operating-system permissions still apply.
    """

    def __init__(
        self,
        workspace: str | Path,
        *,
        default_timeout: float = 120,
        max_timeout: float = 1800,
        output_limit: int = 50_000,
    ) -> None:
        self.workspace = Path(workspace).resolve()
        if not self.workspace.is_dir():
            raise NotADirectoryError(self.workspace)
        if default_timeout <= 0 or max_timeout < default_timeout:
            raise ValueError("timeout limits must be positive and max_timeout >= default_timeout")
        if output_limit < 256:
            raise ValueError("output_limit must be at least 256 characters")
        self.default_timeout = default_timeout
        self.max_timeout = max_timeout
        self.output_limit = output_limit

    def run(
        self,
        args: Sequence[str],
        *,
        approved: bool = False,
        timeout: float | None = None,
    ) -> CommandResult:
        if isinstance(args, (str, bytes)):
            raise TypeError("pass an argument sequence; shell command strings are not accepted")
        command = tuple(args)
        if not command or any(not isinstance(part, str) or not part for part in command):
            raise ValueError("command arguments must be non-empty strings")
        limit = self.default_timeout if timeout is None else timeout
        if limit <= 0 or limit > self.max_timeout:
            raise ValueError(f"timeout must be between 0 and {self.max_timeout} seconds")

        assessment = assess_command(shlex.join(command))
        if assessment.risk in {Risk.MEDIUM, Risk.HIGH, Risk.CRITICAL} and not approved:
            raise CommandApprovalRequired(
                f"explicit approval required for {assessment.risk.value}-risk command: "
                f"{assessment.reasons[0]}"
            )

        started = time.monotonic()
        try:
            completed = subprocess.run(
                command,
                cwd=self.workspace,
                capture_output=True,
                text=True,
                timeout=limit,
                check=False,
                shell=False,
            )
            stdout, stderr = completed.stdout, completed.stderr
            returncode: int | None = completed.returncode
            timed_out = False
        except subprocess.TimeoutExpired as exc:
            stdout = exc.stdout or ""
            stderr = exc.stderr or ""
            if isinstance(stdout, bytes):
                stdout = stdout.decode("utf-8", errors="replace")
            if isinstance(stderr, bytes):
                stderr = stderr.decode("utf-8", errors="replace")
            returncode = None
            timed_out = True

        stdout = redact_secrets(stdout)
        stderr = redact_secrets(stderr)
        if len(stdout) > self.output_limit:
            stdout = stdout[: self.output_limit] + "\n[output truncated]"
        if len(stderr) > self.output_limit:
            stderr = stderr[: self.output_limit] + "\n[output truncated]"
        return CommandResult(
            args=command,
            returncode=returncode,
            stdout=stdout,
            stderr=stderr,
            duration_seconds=time.monotonic() - started,
            timed_out=timed_out,
        )
