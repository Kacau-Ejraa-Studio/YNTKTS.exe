"""Static dependency impact analysis for Python repositories."""

from __future__ import annotations

import ast
import importlib.util
import os
from collections import defaultdict, deque
from dataclasses import asdict, dataclass
from pathlib import Path

from .project import DEFAULT_IGNORES


TEST_DIR_NAMES = frozenset({"test", "tests"})
TEST_PREFIXES = ("test_",)
TEST_SUFFIXES = ("_test", ".test", ".spec")
MANIFEST_NAMES = frozenset({
    "pyproject.toml", "requirements.txt", "setup.py", "setup.cfg",
    "package.json", "Cargo.toml", "go.mod", "Gemfile", "composer.json",
    "pom.xml", "build.gradle", "build.gradle.kts",
})


@dataclass(frozen=True)
class ImpactReport:
    root: str
    changed_files: tuple[str, ...]
    impacted_files: tuple[str, ...]
    recommended_tests: tuple[str, ...]
    related_manifests: tuple[str, ...]
    unresolved_files: tuple[str, ...]
    files_scanned: int
    truncated: bool

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _module_name(relative_path: Path) -> str | None:
    if relative_path.suffix != ".py":
        return None
    parts = list(relative_path.with_suffix("").parts)
    if parts and parts[0] == "src":
        parts.pop(0)
    if parts[-1] == "__init__":
        parts.pop()
    if not parts:
        return None
    return ".".join(parts)


def _test_file(path: str) -> bool:
    candidate = Path(path)
    name = candidate.name.lower()
    return (
        any(part.lower() in TEST_DIR_NAMES for part in candidate.parts)
        or name.startswith(TEST_PREFIXES)
        or any(name.endswith(suffix + ".py") for suffix in TEST_SUFFIXES)
    )


def _safe_relative(root: Path, item: str) -> str | None:
    candidate = Path(item)
    if candidate.is_absolute():
        return None
    try:
        resolved = (root / candidate).resolve()
        if not resolved.is_relative_to(root):
            return None
        return resolved.relative_to(root).as_posix()
    except (OSError, RuntimeError, ValueError):
        return None


def _imports(path: Path, module_name: str, module_index: dict[str, str]) -> set[str]:
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
    except (OSError, UnicodeError, SyntaxError):
        return set()

    dependencies: set[str] = set()
    package = module_name if path.name == "__init__.py" else module_name.rpartition(".")[0]

    for node in ast.walk(tree):
        candidates: list[str] = []
        if isinstance(node, ast.Import):
            candidates.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                if not package:
                    continue
                relative = "." * node.level + (node.module or "")
                try:
                    base = importlib.util.resolve_name(relative, package)
                except (ImportError, ValueError):
                    continue
            else:
                base = node.module or ""

            if base:
                candidates.append(base)
            for alias in node.names:
                if alias.name != "*":
                    candidates.append(f"{base}.{alias.name}" if base else alias.name)

        for candidate in candidates:
            target = module_index.get(candidate)
            if target:
                dependencies.add(target)

    return dependencies


def analyze_impact(
    root: str | Path,
    changed_files: list[str] | tuple[str, ...],
    *,
    max_files: int = 10_000,
    max_depth: int = 12,
    ignored_dirs: frozenset[str] = DEFAULT_IGNORES,
) -> ImpactReport:
    """Find Python import dependents and likely tests without executing repository code."""
    if max_files < 1:
        raise ValueError("max_files must be at least 1")
    if max_depth < 0:
        raise ValueError("max_depth cannot be negative")

    project_root = Path(root).resolve()
    if not project_root.is_dir():
        raise NotADirectoryError(project_root)

    normalized: list[str] = []
    unresolved: list[str] = []
    for changed in changed_files:
        relative = _safe_relative(project_root, changed)
        if relative is None:
            unresolved.append(str(changed))
        elif relative not in normalized:
            normalized.append(relative)

    python_files: list[Path] = []
    manifests: set[str] = set()
    files_scanned = 0
    truncated = False

    for current, directories, filenames in os.walk(project_root, followlinks=False):
        current_path = Path(current)
        depth = len(current_path.relative_to(project_root).parts)
        directories[:] = [
            name for name in directories
            if name not in ignored_dirs
            and (current_path / name).resolve().is_relative_to(project_root)
        ]
        if depth >= max_depth:
            directories[:] = []

        for filename in sorted(filenames):
            if files_scanned >= max_files:
                truncated = True
                break
            item = current_path / filename
            try:
                if not item.resolve().is_relative_to(project_root):
                    continue
            except (OSError, RuntimeError):
                continue
            files_scanned += 1
            relative = item.relative_to(project_root).as_posix()
            if filename in MANIFEST_NAMES or (
                filename.startswith("requirements") and filename.endswith(".txt")
            ):
                manifests.add(relative)
            if item.suffix == ".py":
                python_files.append(item)
        if truncated:
            break

    module_index: dict[str, str] = {}
    path_to_module: dict[str, str] = {}
    for item in python_files:
        relative = item.relative_to(project_root).as_posix()
        module = _module_name(Path(relative))
        if module:
            module_index[module] = relative
            path_to_module[relative] = module

    reverse_graph: dict[str, set[str]] = defaultdict(set)
    known_files = set(path_to_module)
    for item in python_files:
        relative = item.relative_to(project_root).as_posix()
        module = path_to_module.get(relative)
        if not module:
            continue
        for dependency in _imports(item, module, module_index):
            if dependency in known_files:
                reverse_graph[dependency].add(relative)

    found_changed = [item for item in normalized if item in known_files]
    unresolved.extend(item for item in normalized if item not in known_files and not (project_root / item).is_file())

    impacted = set(found_changed)
    queue = deque(found_changed)
    while queue:
        current = queue.popleft()
        for dependent in reverse_graph.get(current, ()):
            if dependent not in impacted:
                impacted.add(dependent)
                queue.append(dependent)

    tests = {item for item in impacted if _test_file(item)}
    for changed in found_changed:
        stem = Path(changed).stem
        for known in known_files:
            candidate = Path(known)
            if not _test_file(known):
                continue
            test_stem = candidate.stem.lower()
            if (
                test_stem == f"test_{stem}".lower()
                or test_stem == f"{stem}_test".lower()
                or test_stem in {f"{stem}.test", f"{stem}.spec"}
            ):
                tests.add(known)

    related_manifests = set(normalized) & manifests
    return ImpactReport(
        root=str(project_root),
        changed_files=tuple(normalized),
        impacted_files=tuple(sorted(impacted)),
        recommended_tests=tuple(sorted(tests)),
        related_manifests=tuple(sorted(related_manifests)),
        unresolved_files=tuple(sorted(set(unresolved))),
        files_scanned=files_scanned,
        truncated=truncated,
    )
