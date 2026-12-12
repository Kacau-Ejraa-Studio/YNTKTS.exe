"""Approval-gated workspace change sets with conflict checks and rollback."""

from __future__ import annotations

import hashlib
import os
import re
import stat
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Sequence
from uuid import uuid4

from .verification import VerificationCheck, VerificationReport, VerificationRunner


class ChangeSetApprovalRequired(PermissionError):
    """Raised when a proposed change set has not been explicitly approved."""


class ChangeSetConflict(RuntimeError):
    """Raised when a path, digest, or workspace constraint no longer matches."""


class ChangeSetApplyError(RuntimeError):
    """A change set failed; rollback_error is set when rollback was incomplete."""

    def __init__(self, message: str, *, rollback_error: str | None = None) -> None:
        super().__init__(message)
        self.rollback_error = rollback_error


@dataclass(frozen=True)
class FileChange:
    """One proposed file operation.

    A missing expected_sha256 means create-only. An expected digest means
    update/delete only if the current file still has this exact content.
    Set content=None to delete a file.
    """

    path: str
    content: str | None
    expected_sha256: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.path, str) or not self.path.strip():
            raise ValueError("change path cannot be empty")
        if self.content is not None and not isinstance(self.content, str):
            raise TypeError("file content must be text or None")
        if self.expected_sha256 is not None and not isinstance(self.expected_sha256, str):
            raise TypeError("expected_sha256 must be text or None")
        if self.content is None and self.expected_sha256 is None:
            raise ValueError("deletion requires expected_sha256")


@dataclass(frozen=True)
class ChangeSet:
    summary: str
    changes: tuple[FileChange, ...]
    id: str = field(default_factory=lambda: uuid4().hex[:12])

    def __post_init__(self) -> None:
        if not self.summary.strip():
            raise ValueError("change set summary cannot be empty")
        if not self.changes:
            raise ValueError("change set must contain at least one file change")
        paths = [change.path for change in self.changes]
        if len(paths) != len(set(paths)):
            raise ValueError("change set contains duplicate paths")
        if not self.id.strip():
            raise ValueError("change set id cannot be empty")


@dataclass(frozen=True)
class ChangePreviewItem:
    path: str
    action: str
    before_sha256: str | None
    after_sha256: str | None
    before_bytes: int
    after_bytes: int


@dataclass(frozen=True)
class ChangeSetPreview:
    change_set_id: str
    summary: str
    items: tuple[ChangePreviewItem, ...]
    total_bytes: int

    def to_dict(self) -> dict[str, object]:
        return {
            "change_set_id": self.change_set_id,
            "summary": self.summary,
            "total_bytes": self.total_bytes,
            "items": [
                {
                    "path": item.path,
                    "action": item.action,
                    "before_sha256": item.before_sha256,
                    "after_sha256": item.after_sha256,
                    "before_bytes": item.before_bytes,
                    "after_bytes": item.after_bytes,
                }
                for item in self.items
            ],
        }


@dataclass(frozen=True)
class ChangeSetResult:
    change_set_id: str
    applied_paths: tuple[str, ...]
    rolled_back: bool = False
    rollback_attempted: bool = False
    rollback_error: str | None = None
    verification: VerificationReport | None = None
    verified: bool | None = None


@dataclass(frozen=True)
class _PreparedChange:
    change: FileChange
    target: Path
    action: str
    content_bytes: bytes | None
    original_bytes: bytes | None
    original_mode: int | None
    before_sha256: str | None
    after_sha256: str | None


@dataclass(frozen=True)
class _CommitState:
    prepared: tuple[_PreparedChange, ...]
    applied: tuple[_PreparedChange, ...]
    created_dirs: tuple[Path, ...]


def sha256_text(content: str) -> str:
    """Return the SHA-256 digest used for optimistic file-change checks."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


class ChangeSetApplier:
    """Apply bounded text changes only after preview and explicit approval.

    Each replacement is staged and applied atomically with os.replace.
    Multi-file rollback is best effort: if another process changes a file
    during verification, the applier refuses to overwrite that external edit.
    This is not an OS sandbox or a crash-proof filesystem transaction.
    """

    _PROTECTED_DIRS = frozenset({
        ".git", ".yntkts", ".venv", "venv", "node_modules", "__pycache__",
    })

    def __init__(
        self,
        workspace: str | Path,
        *,
        max_files: int = 50,
        max_file_bytes: int = 1_000_000,
        max_total_bytes: int = 5_000_000,
    ) -> None:
        self.root = Path(workspace).resolve()
        if not self.root.is_dir():
            raise NotADirectoryError(self.root)
        if not 1 <= max_files <= 500:
            raise ValueError("max_files must be between 1 and 500")
        if max_file_bytes < 1 or max_total_bytes < max_file_bytes:
            raise ValueError("byte limits must be positive and total >= per-file")
        self.max_files = max_files
        self.max_file_bytes = max_file_bytes
        self.max_total_bytes = max_total_bytes
        self._lock = threading.RLock()

    @staticmethod
    def _lstat(path: Path):
        try:
            return path.lstat()
        except FileNotFoundError:
            return None

    def _target(self, raw_path: str) -> Path:
        if "\\" in raw_path:
            raise ChangeSetConflict("backslashes are not accepted in workspace paths")
        posix = PurePosixPath(raw_path)
        windows = PureWindowsPath(raw_path)
        if (
            posix.is_absolute()
            or windows.is_absolute()
            or windows.drive
            or posix.as_posix() != raw_path
            or any(part in {"", ".", ".."} for part in posix.parts)
        ):
            raise ChangeSetConflict("change path must be a normalized workspace-relative path")
        if any(part in self._PROTECTED_DIRS for part in posix.parts):
            raise ChangeSetConflict("change set targets a protected/generated directory")

        target = self.root.joinpath(*posix.parts)
        cursor = self.root
        for part in posix.parts[:-1]:
            cursor = cursor / part
            info = self._lstat(cursor)
            if info is None:
                continue
            if stat.S_ISLNK(info.st_mode):
                raise ChangeSetConflict("symlinked parent directories are not accepted")
            if not stat.S_ISDIR(info.st_mode):
                raise ChangeSetConflict("a parent path component is not a directory")

        info = self._lstat(target)
        if info is not None:
            if stat.S_ISLNK(info.st_mode):
                raise ChangeSetConflict("symlink targets are not accepted")
            if not stat.S_ISREG(info.st_mode):
                raise ChangeSetConflict("only regular files can be changed")
        return target

    def _prepare(self, change_set: ChangeSet) -> tuple[_PreparedChange, ...]:
        if len(change_set.changes) > self.max_files:
            raise ChangeSetConflict(f"change set exceeds the {self.max_files}-file limit")

        prepared: list[_PreparedChange] = []
        total_bytes = 0
        for change in change_set.changes:
            target = self._target(change.path)
            info = self._lstat(target)
            exists = info is not None
            if info is not None and info.st_size > self.max_file_bytes:
                raise ChangeSetConflict(f"file exceeds per-file byte limit: {change.path}")
            original = target.read_bytes() if exists else None
            original_mode = stat.S_IMODE(info.st_mode) if info is not None else None
            before_sha = hashlib.sha256(original).hexdigest() if original is not None else None

            expected = change.expected_sha256
            if expected is not None:
                if not re.fullmatch(r"[0-9a-fA-F]{64}", expected):
                    raise ValueError(f"invalid SHA-256 digest for {change.path}")
                if not exists:
                    raise ChangeSetConflict(f"expected existing file is missing: {change.path}")
                if before_sha != expected.lower():
                    raise ChangeSetConflict(f"file changed since preview: {change.path}")
            elif exists:
                raise ChangeSetConflict(f"create would overwrite an existing file: {change.path}")

            if change.content is None:
                if expected is None:
                    raise ValueError(f"deletion requires expected_sha256: {change.path}")
                action = "delete"
                content_bytes = None
                after_sha = None
            else:
                content_bytes = change.content.encode("utf-8")
                action = "create" if expected is None else "update"
                after_sha = hashlib.sha256(content_bytes).hexdigest()

            before_size = len(original) if original is not None else 0
            after_size = len(content_bytes) if content_bytes is not None else 0
            if max(before_size, after_size) > self.max_file_bytes:
                raise ChangeSetConflict(f"file exceeds per-file byte limit: {change.path}")
            total_bytes += before_size + after_size
            if total_bytes > self.max_total_bytes:
                raise ChangeSetConflict("change set exceeds total byte limit")

            prepared.append(_PreparedChange(
                change, target, action, content_bytes, original, original_mode,
                before_sha, after_sha,
            ))
        return tuple(prepared)

    @staticmethod
    def _preview(change_set: ChangeSet, prepared: tuple[_PreparedChange, ...]) -> ChangeSetPreview:
        items = tuple(ChangePreviewItem(
            path=item.change.path,
            action=item.action,
            before_sha256=item.before_sha256,
            after_sha256=item.after_sha256,
            before_bytes=len(item.original_bytes) if item.original_bytes is not None else 0,
            after_bytes=len(item.content_bytes) if item.content_bytes is not None else 0,
        ) for item in prepared)
        total = sum(item.before_bytes + item.after_bytes for item in items)
        return ChangeSetPreview(change_set.id, change_set.summary, items, total)

    def preview(self, change_set: ChangeSet) -> ChangeSetPreview:
        """Validate the complete set and return a no-write preview."""
        with self._lock:
            return self._preview(change_set, self._prepare(change_set))

    def _ensure_parent(self, target: Path, created_dirs: list[Path]) -> None:
        relative = target.parent.relative_to(self.root)
        cursor = self.root
        for part in relative.parts:
            cursor = cursor / part
            info = self._lstat(cursor)
            if info is None:
                try:
                    cursor.mkdir()
                    created_dirs.append(cursor)
                except FileExistsError:
                    info = self._lstat(cursor)
                    if info is None or stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
                        raise ChangeSetConflict("workspace parent changed during apply") from None
            elif stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
                raise ChangeSetConflict("workspace parent is no longer a safe directory")

    @staticmethod
    def _stage(target: Path, content: bytes, mode: int | None) -> Path:
        descriptor, filename = tempfile.mkstemp(prefix=".yntkts-stage-", dir=target.parent)
        staged = Path(filename)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(staged, mode if mode is not None else 0o644)
            return staged
        except Exception:
            staged.unlink(missing_ok=True)
            raise

    def _assert_original(self, item: _PreparedChange) -> None:
        info = self._lstat(item.target)
        if item.original_bytes is None:
            if info is not None:
                raise ChangeSetConflict(f"file appeared during apply: {item.change.path}")
            return
        if info is None or stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
            raise ChangeSetConflict(f"file disappeared or changed type: {item.change.path}")
        current = hashlib.sha256(item.target.read_bytes()).hexdigest()
        if current != item.before_sha256:
            raise ChangeSetConflict(f"file changed during apply: {item.change.path}")

    def _rollback(
        self,
        applied: Sequence[_PreparedChange],
        created_dirs: Sequence[Path],
    ) -> str | None:
        errors: list[str] = []
        for item in reversed(applied):
            try:
                info = self._lstat(item.target)
                if item.after_sha256 is None:
                    if info is not None:
                        raise ChangeSetConflict(f"deleted path was recreated: {item.change.path}")
                else:
                    if info is None or stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
                        raise ChangeSetConflict(f"changed path cannot be restored safely: {item.change.path}")
                    current = hashlib.sha256(item.target.read_bytes()).hexdigest()
                    if current != item.after_sha256:
                        raise ChangeSetConflict(f"changed path cannot be overwritten during rollback: {item.change.path}")

                if item.original_bytes is None:
                    item.target.unlink(missing_ok=True)
                else:
                    staged = self._stage(item.target, item.original_bytes, item.original_mode)
                    os.replace(staged, item.target)
            except Exception as exc:
                errors.append(f"{item.change.path}: {type(exc).__name__}")

        for directory in reversed(created_dirs):
            try:
                directory.rmdir()
            except OSError:
                pass
        return "; ".join(errors) if errors else None

    def _commit(self, prepared: tuple[_PreparedChange, ...]) -> _CommitState:
        created_dirs: list[Path] = []
        staged_files: dict[str, Path] = {}
        applied: list[_PreparedChange] = []
        try:
            for item in prepared:
                self._ensure_parent(item.target, created_dirs)
                self._assert_original(item)
                if item.content_bytes is not None:
                    staged_files[item.change.path] = self._stage(
                        item.target, item.content_bytes, item.original_mode
                    )

            for item in prepared:
                self._assert_original(item)
                if item.content_bytes is None:
                    item.target.unlink()
                else:
                    os.replace(staged_files[item.change.path], item.target)
                applied.append(item)

            return _CommitState(prepared, tuple(applied), tuple(created_dirs))
        except Exception as exc:
            rollback_error = self._rollback(applied, created_dirs)
            suffix = f"; rollback incomplete: {rollback_error}" if rollback_error else ""
            raise ChangeSetApplyError(
                f"change set apply failed ({type(exc).__name__}){suffix}",
                rollback_error=rollback_error,
            ) from None
        finally:
            for staged in staged_files.values():
                staged.unlink(missing_ok=True)

    def apply(self, change_set: ChangeSet, *, approved: bool = False) -> ChangeSetResult:
        """Apply the validated change set; approval is mandatory."""
        if not approved:
            raise ChangeSetApprovalRequired("preview the change set and pass approved=True to apply it")
        with self._lock:
            prepared = self._prepare(change_set)
            state = self._commit(prepared)
            return ChangeSetResult(
                change_set.id,
                tuple(item.change.path for item in state.applied),
            )

    def apply_and_verify(
        self,
        change_set: ChangeSet,
        checks: Sequence[VerificationCheck],
        verification_runner: VerificationRunner,
        *,
        approved: bool = False,
    ) -> ChangeSetResult:
        """Apply changes, run checks, and roll back when a required check fails."""
        if not approved:
            raise ChangeSetApprovalRequired("explicit approval is required before applying changes")
        if not checks:
            raise ValueError("at least one verification check is required")

        with self._lock:
            prepared = self._prepare(change_set)
            state = self._commit(prepared)
            try:
                report = verification_runner.run(list(checks))
            except Exception as exc:
                rollback_error = self._rollback(state.applied, state.created_dirs)
                suffix = f"; rollback incomplete: {rollback_error}" if rollback_error else ""
                raise ChangeSetApplyError(
                    f"verification runner failed ({type(exc).__name__}){suffix}",
                    rollback_error=rollback_error,
                ) from None

            if not report.ok or not report.fully_verified:
                rollback_error = self._rollback(state.applied, state.created_dirs)
                return ChangeSetResult(
                    change_set_id=change_set.id,
                    applied_paths=tuple(item.change.path for item in state.applied),
                    rolled_back=rollback_error is None,
                    rollback_attempted=True,
                    rollback_error=rollback_error,
                    verification=report,
                    verified=False,
                )

            return ChangeSetResult(
                change_set_id=change_set.id,
                applied_paths=tuple(item.change.path for item in state.applied),
                verification=report,
                verified=report.fully_verified,
            )
