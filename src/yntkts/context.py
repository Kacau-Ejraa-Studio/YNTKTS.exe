"""Selective project context files and first-run setup."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .settings import SetupChoice


_CONTEXT_DIR = ".yntkts"
_DEFAULTS = {
    "CONTEXT.md": "# Project Context\n\n## Purpose\nDescribe what this project does.\n\n## Stack\nRecord verified languages, frameworks, and runtimes.\n\n## Architecture\nRecord stable module boundaries and entry points.\n",
    "STATE.md": "# Current State\n\n- Status: initial setup\n- Active tasks: none recorded\n- Pending tasks: none recorded\n- Blocked tasks: none recorded\n- Last verified commit: unknown\n- Next action: inspect repository and update this file with verified facts.\n",
    "DECISIONS.md": "# Durable Decisions\n\nRecord only decisions that remain valid. Include date, rationale, and supersession notes.\n",
    "HISTORY.md": "# Delivery History\n\nAppend concise summaries of meaningful completed work, evidence, and remaining risks.\n",
}


@dataclass(frozen=True)
class SetupResult:
    choice: SetupChoice
    created: tuple[str, ...]
    preserved: tuple[str, ...]
    deferred: bool


class ContextManager:
    """Creates and reads only named project context files; never stores credentials."""

    def __init__(self, root: str | Path = ".") -> None:
        self.root = Path(root).resolve()
        self.directory = self.root / _CONTEXT_DIR

    def setup(self, choice: SetupChoice = SetupChoice.QUICK) -> SetupResult:
        choice = SetupChoice(choice)
        if choice in {SetupChoice.SKIP, SetupChoice.LATER}:
            return SetupResult(choice, (), (), True)
        self.directory.mkdir(parents=True, exist_ok=True)
        created: list[str] = []
        preserved: list[str] = []
        for name, content in _DEFAULTS.items():
            target = self.directory / name
            if target.exists():
                preserved.append(name)
            else:
                target.write_text(content, encoding="utf-8")
                created.append(name)
        return SetupResult(choice, tuple(created), tuple(preserved), False)

    def read(self, names: tuple[str, ...] = ("CONTEXT.md", "STATE.md", "DECISIONS.md")) -> dict[str, str]:
        result: dict[str, str] = {}
        allowed = set(_DEFAULTS)
        for name in names:
            if name not in allowed:
                raise ValueError(f"unsupported context file: {name}")
            path = self.directory / name
            if path.is_file():
                result[name] = path.read_text(encoding="utf-8")
        return result

    def update(self, name: str, content: str, *, append: bool = False) -> Path:
        if name not in _DEFAULTS:
            raise ValueError(f"unsupported context file: {name}")
        if len(content) > 50_000:
            raise ValueError("context update exceeds 50000 characters")
        lowered = content.casefold()
        if any(term in lowered for term in ("api_key=", "access_token=", "password=")):
            raise ValueError("context files must not contain credentials")
        self.directory.mkdir(parents=True, exist_ok=True)
        target = self.directory / name
        if append and target.exists():
            previous = target.read_text(encoding="utf-8")
            target.write_text(previous.rstrip() + "\n\n" + content.strip() + "\n", encoding="utf-8")
        else:
            target.write_text(content, encoding="utf-8")
        return target
