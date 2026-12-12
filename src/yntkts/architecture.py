"""Bounded repository architecture graph and symbol index.

This module performs read-only static inspection. It never imports or executes
project code. Edges are source-level dependency hints, not runtime call graphs.
"""
from __future__ import annotations

import ast
import os
import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from .impact import (
    MAX_SOURCE_BYTES,
    MANIFEST_NAMES,
    SourceIndex,
    _BuiltinAnalyzer,
    _safe_relative,
)
from .project import DEFAULT_IGNORES, LANGUAGE_BY_SUFFIX


@dataclass(frozen=True)
class ArchitectureNode:
    path: str
    language: str
    lines: int
    bytes: int
    symbols: tuple[str, ...] = ()


@dataclass(frozen=True)
class ArchitectureEdge:
    source: str
    target: str
    kind: str = "imports"


@dataclass(frozen=True)
class ArchitectureGraph:
    root: str
    nodes: tuple[ArchitectureNode, ...]
    edges: tuple[ArchitectureEdge, ...]
    clusters: dict[str, tuple[str, ...]]
    cycles: tuple[tuple[str, ...], ...]
    hubs: tuple[str, ...]
    orphans: tuple[str, ...]
    manifests: tuple[str, ...]
    files_scanned: int
    truncated: bool

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _symbols(path: str, source: str) -> tuple[str, ...]:
    suffix = Path(path).suffix.lower()
    found: set[str] = set()
    if suffix in {".py", ".pyi"}:
        try:
            tree = ast.parse(source, filename=path)
        except SyntaxError:
            return ()
        for item in tree.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                found.add(item.name)
    else:
        patterns = (
            r"(?m)^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)",
            r"(?m)^\s*(?:export\s+)?class\s+([A-Za-z_$][\w$]*)",
            r"(?m)^\s*(?:pub\s+)?(?:async\s+)?fn\s+([A-Za-z_]\w*)",
            r"(?m)^\s*(?:pub\s+)?struct\s+([A-Za-z_]\w*)",
            r"(?m)^\s*(?:pub\s+)?enum\s+([A-Za-z_]\w*)",
            r"(?m)^\s*(?:def|class|module)\s+([A-Za-z_]\w*)",
            r"(?m)^\s*(?:public\s+)?(?:class|interface|record)\s+([A-Za-z_]\w*)",
        )
        for pattern in patterns:
            found.update(re.findall(pattern, source))
    return tuple(sorted(found))


def _strong_components(graph: dict[str, set[str]]) -> tuple[tuple[str, ...], ...]:
    """Iterative Kosaraju SCC; avoids recursion limits on large repositories."""
    nodes = set(graph)
    for targets in graph.values():
        nodes.update(targets)
    reverse: dict[str, set[str]] = defaultdict(set)
    for source, targets in graph.items():
        for target in targets:
            reverse[target].add(source)

    visited: set[str] = set()
    order: list[str] = []
    for start in sorted(nodes):
        if start in visited:
            continue
        visited.add(start)
        stack: list[tuple[str, bool]] = [(start, False)]
        while stack:
            node, expanded = stack.pop()
            if expanded:
                order.append(node)
                continue
            stack.append((node, True))
            for target in sorted(graph.get(node, ()), reverse=True):
                if target not in visited:
                    visited.add(target)
                    stack.append((target, False))

    assigned: set[str] = set()
    components: list[tuple[str, ...]] = []
    for start in reversed(order):
        if start in assigned:
            continue
        component: list[str] = []
        pending = [start]
        assigned.add(start)
        while pending:
            node = pending.pop()
            component.append(node)
            for target in reverse.get(node, ()):
                if target not in assigned:
                    assigned.add(target)
                    pending.append(target)
        if len(component) > 1 or start in graph.get(start, set()):
            components.append(tuple(sorted(component)))
    return tuple(sorted(components))


def build_architecture_graph(
    root: str | Path,
    *,
    max_files: int = 10_000,
    max_depth: int = 12,
    ignored_dirs: frozenset[str] = DEFAULT_IGNORES,
    analyzers: Iterable[object] = (),
) -> ArchitectureGraph:
    """Build a bounded file dependency graph, language clusters, symbols and cycles."""
    if max_files < 1:
        raise ValueError("max_files must be at least 1")
    if max_depth < 0:
        raise ValueError("max_depth cannot be negative")
    project_root = Path(root).resolve()
    if not project_root.is_dir():
        raise NotADirectoryError(project_root)

    extra = tuple(analyzers)
    builtin = _BuiltinAnalyzer()
    by_extension = {ext.lower(): builtin for ext in builtin.extensions}
    for analyzer in extra:
        for ext in analyzer.extensions:
            if not ext.startswith("."):
                raise ValueError("analyzer extensions must start with a dot")
            by_extension[ext.lower()] = analyzer
    source_extensions = set(LANGUAGE_BY_SUFFIX) | set(by_extension)

    source_files: list[str] = []
    manifests: set[str] = set()
    scanned = 0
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
            truncated = truncated or bool(directories)
            directories[:] = []
        for filename in sorted(filenames):
            if scanned >= max_files:
                truncated = True
                break
            item = current_path / filename
            try:
                if not item.resolve().is_relative_to(project_root):
                    continue
            except (OSError, RuntimeError):
                continue
            scanned += 1
            relative = item.relative_to(project_root).as_posix()
            if filename in MANIFEST_NAMES or (
                filename.startswith("requirements") and filename.endswith(".txt")
            ):
                manifests.add(relative)
            if item.suffix.lower() in source_extensions:
                source_files.append(relative)
        if truncated:
            break

    index = SourceIndex(project_root, source_files)
    nodes: list[ArchitectureNode] = []
    edges: set[tuple[str, str]] = set()
    clusters: dict[str, list[str]] = defaultdict(list)
    adjacency: dict[str, set[str]] = defaultdict(set)
    reverse: dict[str, set[str]] = defaultdict(set)

    for relative in sorted(source_files):
        path = project_root / relative
        try:
            size = path.stat().st_size
        except OSError:
            continue
        source = index.read(relative)
        language = LANGUAGE_BY_SUFFIX.get(path.suffix, "Unknown")
        nodes.append(ArchitectureNode(
            relative, language, source.count("\n") + (1 if source else 0),
            min(size, MAX_SOURCE_BYTES), _symbols(relative, source),
        ))
        clusters[language].append(relative)
        analyzer = by_extension.get(path.suffix.lower())
        if analyzer is None:
            continue
        try:
            dependencies = analyzer.dependencies(Path(relative), source, index)
        except Exception:
            continue
        for dependency in dependencies:
            safe = _safe_relative(project_root, str(dependency))
            if safe and safe in index.file_set and safe != relative:
                edges.add((relative, safe))
                adjacency[relative].add(safe)
                reverse[safe].add(relative)

    node_paths = {node.path for node in nodes}
    all_paths = node_paths
    orphans = tuple(sorted(
        path for path in all_paths
        if not adjacency.get(path) and not reverse.get(path)
    ))
    hubs = tuple(sorted(
        all_paths,
        key=lambda path: (-(len(adjacency.get(path, ())) + len(reverse.get(path, ()))), path)
    )[:min(10, len(all_paths))])
    # Keep hubs meaningful: omit files with no graph relationships.
    hubs = tuple(path for path in hubs if adjacency.get(path) or reverse.get(path))
    return ArchitectureGraph(
        root=str(project_root),
        nodes=tuple(nodes),
        edges=tuple(ArchitectureEdge(source, target) for source, target in sorted(edges)),
        clusters={key: tuple(sorted(value)) for key, value in sorted(clusters.items())},
        cycles=_strong_components({path: adjacency.get(path, set()) for path in all_paths}),
        hubs=hubs,
        orphans=orphans,
        manifests=tuple(sorted(manifests)),
        files_scanned=scanned,
        truncated=truncated,
    )
