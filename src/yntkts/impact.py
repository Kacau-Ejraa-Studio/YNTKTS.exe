"""Static, extensible dependency impact analysis across common languages.

The built-in analyzers are intentionally conservative: they inspect source text,
never execute project code, and report unsupported files instead of guessing.
"""
from __future__ import annotations

import ast
import importlib.util
import os
import re
from collections import defaultdict, deque
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Protocol

from .project import DEFAULT_IGNORES, LANGUAGE_BY_SUFFIX

MANIFEST_NAMES = frozenset({
    "pyproject.toml", "requirements.txt", "setup.py", "setup.cfg", "Pipfile",
    "package.json", "Cargo.toml", "go.mod", "Gemfile", "composer.json",
    "pom.xml", "build.gradle", "build.gradle.kts", "pubspec.yaml",
    "Package.swift", "mix.exs", "Makefile", "CMakeLists.txt",
})
MAX_SOURCE_BYTES = 1_000_000
_SOURCE_EXTENSIONS = frozenset(LANGUAGE_BY_SUFFIX)

# Built-in static parsers. New language integrations can implement ImportAnalyzer.
_ANALYZED_EXTENSIONS = frozenset({
    ".py", ".pyi",
    ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts",
    ".go", ".rs", ".java", ".kt", ".kts",
    ".cs", ".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".hh",
    ".rb", ".php", ".dart", ".ex", ".exs", ".lua", ".swift",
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
    languages_analyzed: tuple[str, ...] = ()
    unsupported_files: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class ImportAnalyzer(Protocol):
    """Extension point for a host or package to analyze another source language.

    Return repository-relative paths for dependencies of the supplied file.
    The core validates every returned path against the bounded source index.
    """

    name: str
    extensions: frozenset[str]

    def dependencies(
        self, path: Path, source: str, index: "SourceIndex"
    ) -> Iterable[str]:
        ...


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


class SourceIndex:
    """Bounded, read-only view of source paths and common module conventions."""

    def __init__(self, root: Path, files: Iterable[str]) -> None:
        self.root = root
        self.files = tuple(sorted(set(files)))
        self.file_set = set(self.files)
        self.by_parent: dict[str, list[str]] = defaultdict(list)
        self.by_stem: dict[str, list[str]] = defaultdict(list)
        for relative in self.files:
            path = Path(relative)
            self.by_parent[path.parent.as_posix()].append(relative)
            self.by_stem[path.stem].append(relative)

        self.python_modules: dict[str, str] = {}
        self.java_packages: dict[str, set[str]] = defaultdict(set)
        self.csharp_namespaces: dict[str, set[str]] = defaultdict(set)
        self.swift_modules: dict[str, set[str]] = defaultdict(set)
        for relative in self.files:
            path = Path(relative)
            if path.suffix.lower() in {".py", ".pyi"}:
                module = self._python_module(path)
                if module:
                    self.python_modules[module] = relative
            if path.suffix.lower() in {".java", ".kt", ".kts"}:
                source = self.read(relative)
                package = re.search(r"(?m)^\s*package\s+([\w.]+)\s*;?", source)
                if package:
                    self.java_packages[package.group(1)].add(relative)
            if path.suffix.lower() == ".cs":
                source = self.read(relative)
                for match in re.finditer(
                    r"(?m)^\s*namespace\s+([\w.]+)\s*[;{]", source
                ):
                    self.csharp_namespaces[match.group(1)].add(relative)
            if path.suffix.lower() == ".swift":
                self.swift_modules[path.stem].add(relative)
                self.swift_modules[path.parent.name].add(relative)

        self.go_module = ""
        go_mod = root / "go.mod"
        try:
            if go_mod.is_file() and go_mod.stat().st_size <= MAX_SOURCE_BYTES:
                match = re.search(
                    r"(?m)^\s*module\s+(\S+)", go_mod.read_text(encoding="utf-8")
                )
                if match:
                    self.go_module = match.group(1)
        except (OSError, UnicodeError):
            pass

    @staticmethod
    def _python_module(path: Path) -> str | None:
        parts = list(path.with_suffix("").parts)
        if parts and parts[0] == "src":
            parts.pop(0)
        if parts and parts[-1] == "__init__":
            parts.pop()
        return ".".join(parts) if parts else None

    def read(self, relative: str) -> str:
        path = self.root / relative
        try:
            if path.stat().st_size > MAX_SOURCE_BYTES:
                return ""
            return path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            return ""

    def resolve_relative(
        self, importer: str, specifier: str, extensions: tuple[str, ...]
    ) -> set[str]:
        """Resolve a local path import, including conventional index/module files."""
        if not specifier or "\x00" in specifier:
            return set()
        raw = Path(specifier)
        if raw.is_absolute():
            return set()
        base = (Path(importer).parent / raw).as_posix()
        base_path = Path(base)
        candidates: list[str] = []
        if base_path.suffix:
            candidates.append(base_path.as_posix())
        else:
            candidates.extend(base_path.with_suffix(ext).as_posix() for ext in extensions)
            candidates.extend(
                (base_path / ("index" + ext)).as_posix() for ext in extensions
            )
            candidates.extend(
                (base_path / ("mod" + ext)).as_posix() for ext in extensions
            )
        found = set()
        for candidate in candidates:
            safe = _safe_relative(self.root, candidate)
            if safe in self.file_set:
                found.add(safe)
        return found

    def resolve_from_root(self, specifier: str, extensions: tuple[str, ...]) -> set[str]:
        base = Path(specifier)
        candidates = ([base.as_posix()] if base.suffix else [
            base.with_suffix(ext).as_posix() for ext in extensions
        ] + [(base / ("mod" + ext)).as_posix() for ext in extensions])
        return {
            safe for candidate in candidates
            if (safe := _safe_relative(self.root, candidate)) in self.file_set
        }

    def resolve_package_directory(self, directory: str, extension: str) -> set[str]:
        prefix = directory.strip("/")
        return {
            item for item in self.files
            if Path(item).suffix.lower() == extension.lower()
            and Path(item).parent.as_posix() == prefix
        }


def _python_dependencies(relative: str, source: str, index: SourceIndex) -> set[str]:
    try:
        tree = ast.parse(source, filename=relative)
    except SyntaxError:
        return set()
    module = SourceIndex._python_module(Path(relative))
    if not module:
        return set()
    package = module if Path(relative).name == "__init__.py" else module.rpartition(".")[0]
    dependencies: set[str] = set()
    for node in ast.walk(tree):
        candidates: list[str] = []
        if isinstance(node, ast.Import):
            candidates.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                if not package:
                    continue
                relative_name = "." * node.level + (node.module or "")
                try:
                    base = importlib.util.resolve_name(relative_name, package)
                except (ImportError, ValueError):
                    continue
            else:
                base = node.module or ""
            if base:
                candidates.append(base)
            candidates.extend(
                f"{base}.{alias.name}" if base else alias.name
                for alias in node.names if alias.name != "*"
            )
        for candidate in candidates:
            target = index.python_modules.get(candidate)
            if target:
                dependencies.add(target)
    return dependencies


def _javascript_dependencies(relative: str, source: str, index: SourceIndex) -> set[str]:
    specs = re.findall(
        r"""(?x)
        (?:\bfrom\s*|\bimport\s*(?:\(\s*)?|\brequire\s*\(\s*)
        ["']([^"']+)["']
        """, source
    )
    extensions = (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs", ".json")
    result: set[str] = set()
    for spec in specs:
        if spec.startswith("."):
            result.update(index.resolve_relative(relative, spec, extensions))
    return result


def _go_dependencies(source: str, index: SourceIndex) -> set[str]:
    if not index.go_module:
        return set()
    specs = re.findall(r'"([^"]+)"', source)
    result: set[str] = set()
    prefix = index.go_module.rstrip("/") + "/"
    for spec in specs:
        if spec.startswith(prefix):
            directory = spec[len(prefix):]
            result.update(index.resolve_package_directory(directory, ".go"))
    return result


def _rust_dependencies(relative: str, source: str, index: SourceIndex) -> set[str]:
    result: set[str] = set()
    parent = Path(relative).parent
    extensions = (".rs",)
    for name in re.findall(r"(?m)^\s*(?:pub\s+)?mod\s+([A-Za-z_]\w*)\s*;", source):
        result.update(index.resolve_relative(relative, name, extensions))
    crate_root = Path("src")
    for candidate_root in (Path("src/lib.rs"), Path("src/main.rs"), Path("src/bin")):
        if (index.root / candidate_root).exists():
            crate_root = candidate_root if candidate_root.is_dir() else candidate_root.parent
            break
    for match in re.finditer(r"\buse\s+((?:crate|self|super)::[\w:]+)", source):
        parts = match.group(1).split("::")
        if parts[0] == "crate":
            base = crate_root
            parts = parts[1:]
        elif parts[0] == "self":
            base = parent
            parts = parts[1:]
        else:
            base = parent.parent
            parts = parts[1:]
        if not parts:
            continue
        for length in range(len(parts), 0, -1):
            candidate = (base / Path(*parts[:length])).as_posix()
            result.update(index.resolve_from_root(candidate, extensions))
    return result


def _jvm_dependencies(source: str, index: SourceIndex) -> set[str]:
    result: set[str] = set()
    for spec in re.findall(r"(?m)^\s*import\s+(?:static\s+)?([\w.*]+)\s*;?", source):
        if spec.endswith(".*"):
            result.update(index.java_packages.get(spec[:-2], ()))
            continue
        package, _, symbol = spec.rpartition(".")
        candidates = index.java_packages.get(package, ())
        result.update(
            item for item in candidates if Path(item).stem == symbol
        )
    return result


def _csharp_dependencies(source: str, index: SourceIndex) -> set[str]:
    result: set[str] = set()
    for namespace in re.findall(r"(?m)^\s*using\s+([\w.]+)\s*;", source):
        result.update(index.csharp_namespaces.get(namespace, ()))
    return result


def _c_cpp_dependencies(relative: str, source: str, index: SourceIndex) -> set[str]:
    result: set[str] = set()
    for spec in re.findall(r'(?m)^\s*#\s*include\s+"([^"]+)"', source):
        result.update(
            index.resolve_relative(relative, spec, (".h", ".hpp", ".hh", ".hxx", ".c", ".cc", ".cpp"))
        )
    return result


def _ruby_dependencies(relative: str, source: str, index: SourceIndex) -> set[str]:
    result: set[str] = set()
    for spec in re.findall(r"""require_relative\s*["']([^"']+)["']""", source):
        result.update(index.resolve_relative(relative, spec, (".rb",)))
    return result


def _php_dependencies(relative: str, source: str, index: SourceIndex) -> set[str]:
    result: set[str] = set()
    pattern = r"""(?i)\b(?:require|require_once|include|include_once)\s*(?:\(\s*)?["']([^"']+)["']"""
    for spec in re.findall(pattern, source):
        if spec.startswith(("./", "../")):
            result.update(index.resolve_relative(relative, spec, (".php", ".inc")))
    return result


def _dart_dependencies(relative: str, source: str, index: SourceIndex) -> set[str]:
    result: set[str] = set()
    specs = re.findall(r"""(?m)^\s*(?:import|export|part)\s+["']([^"']+)["']""", source)
    for spec in specs:
        if spec.startswith(("./", "../")) or not spec.startswith(("package:", "dart:")):
            result.update(index.resolve_relative(relative, spec, (".dart",)))
        elif spec.startswith("package:"):
            package_path = spec[len("package:"):]
            _, _, tail = package_path.partition("/")
            if tail:
                result.update(index.resolve_relative("lib/__entry__.dart", "./" + tail, (".dart",)))
    return result


def _elixir_dependencies(relative: str, source: str, index: SourceIndex) -> set[str]:
    result: set[str] = set()
    for module in re.findall(r"\b(?:alias|import|require)\s+([A-Z][\w.]*)", source):
        spec = "lib/" + module.replace(".", "/").lower()
        target = spec + ".ex"
        if target in index.file_set:
            result.add(target)
    return result


def _lua_dependencies(relative: str, source: str, index: SourceIndex) -> set[str]:
    result: set[str] = set()
    for module in re.findall(r"""require\s*\(?\s*["']([^"']+)["']\s*\)?""", source):
        base = module.replace(".", "/")
        # Honor common same-directory package layouts, then root-based paths.
        # Custom package.path configuration remains host-specific.
        result.update(index.resolve_relative(relative, "./" + base, (".lua",)))
        result.update(index.resolve_from_root(base, (".lua",)))
        init_path = base.rstrip("/") + "/init.lua"
        if init_path in index.file_set:
            result.add(init_path)
        result.update(index.resolve_relative(relative, "./" + base + "/init", (".lua",)))
    return result


def _swift_dependencies(source: str, index: SourceIndex) -> set[str]:
    result: set[str] = set()
    for module in re.findall(r"(?m)^\s*import\s+([A-Za-z_]\w*)", source):
        result.update(index.swift_modules.get(module, ()))
    return result


class _BuiltinAnalyzer:
    name = "yntkts-builtin-static-analyzers"
    extensions = _ANALYZED_EXTENSIONS

    def dependencies(self, path: Path, source: str, index: SourceIndex) -> Iterable[str]:
        relative = path.as_posix()
        extension = path.suffix.lower()
        if extension in {".py", ".pyi"}:
            return _python_dependencies(relative, source, index)
        if extension in {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"}:
            return _javascript_dependencies(relative, source, index)
        if extension == ".go":
            return _go_dependencies(source, index)
        if extension == ".rs":
            return _rust_dependencies(relative, source, index)
        if extension in {".java", ".kt", ".kts"}:
            return _jvm_dependencies(source, index)
        if extension == ".cs":
            return _csharp_dependencies(source, index)
        if extension in {".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".hh"}:
            return _c_cpp_dependencies(relative, source, index)
        if extension == ".rb":
            return _ruby_dependencies(relative, source, index)
        if extension == ".php":
            return _php_dependencies(relative, source, index)
        if extension == ".dart":
            return _dart_dependencies(relative, source, index)
        if extension in {".ex", ".exs"}:
            return _elixir_dependencies(relative, source, index)
        if extension == ".lua":
            return _lua_dependencies(relative, source, index)
        if extension == ".swift":
            return _swift_dependencies(source, index)
        return ()


def _is_test_file(relative: str) -> bool:
    path = Path(relative)
    name = path.name.lower()
    return (
        any(part.lower() in {"test", "tests", "__tests__"} for part in path.parts)
        or name.startswith(("test_", "spec_"))
        or name.endswith(("_test.py", "_spec.rb", ".test.js", ".test.jsx",
                          ".test.ts", ".test.tsx", ".spec.js", ".spec.jsx",
                          ".spec.ts", ".spec.tsx", "_test.go", "_test.rs",
                          "test.java", "tests.java"))
    )


def analyze_impact(
    root: str | Path,
    changed_files: list[str] | tuple[str, ...],
    *,
    max_files: int = 10_000,
    max_depth: int = 12,
    ignored_dirs: frozenset[str] = DEFAULT_IGNORES,
    analyzers: Iterable[ImportAnalyzer] = (),
) -> ImpactReport:
    """Find transitive static dependents and likely tests without running project code.

    Built-ins cover Python, JS/TS, Go, Rust, Java/Kotlin, C#, C/C++, Ruby, PHP,
    Dart, Elixir, Lua, and Swift. Additional analyzers can be supplied by hosts.
    """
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
        relative = _safe_relative(project_root, str(changed))
        if relative is None:
            unresolved.append(str(changed))
        elif relative not in normalized:
            normalized.append(relative)

    extra_analyzers = tuple(analyzers)
    selected_analyzers: list[ImportAnalyzer] = [_BuiltinAnalyzer(), *extra_analyzers]
    analyzer_by_extension: dict[str, ImportAnalyzer] = {}
    for analyzer in selected_analyzers:
        for extension in analyzer.extensions:
            normalized_extension = extension.lower()
            if not normalized_extension.startswith("."):
                raise ValueError("analyzer extensions must start with a dot")
            analyzer_by_extension[normalized_extension] = analyzer
    scan_extensions = set(_SOURCE_EXTENSIONS) | set(analyzer_by_extension)

    all_files: set[str] = set()
    source_files: set[str] = set()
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
            # Pruning any remaining directory means the source index is incomplete.
            truncated = truncated or bool(directories)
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
            all_files.add(relative)
            if filename in MANIFEST_NAMES or (
                filename.startswith("requirements") and filename.endswith(".txt")
            ):
                manifests.add(relative)
            if item.suffix.lower() in scan_extensions:
                source_files.add(relative)
        if truncated:
            break

    index = SourceIndex(project_root, source_files)

    reverse_graph: dict[str, set[str]] = defaultdict(set)
    analyzed_languages: set[str] = set()
    unsupported: set[str] = set()
    for relative in sorted(source_files):
        extension = Path(relative).suffix.lower()
        analyzer = analyzer_by_extension.get(extension)
        if analyzer is None:
            unsupported.add(relative)
            continue
        language = LANGUAGE_BY_SUFFIX.get(extension)
        if language:
            analyzed_languages.add(language)
        source = index.read(relative)
        if not source and (project_root / relative).stat().st_size > MAX_SOURCE_BYTES:
            continue
        try:
            dependencies = analyzer.dependencies(Path(relative), source, index)
        except Exception:
            # A third-party analyzer is an extension point, not a reason to abort
            # the whole repository scan. Its failures leave that file unexpanded.
            continue
        for dependency in dependencies:
            safe = _safe_relative(project_root, str(dependency))
            if safe and safe in source_files and safe != relative:
                reverse_graph[safe].add(relative)

    present_changed = [item for item in normalized if item in all_files]
    for item in normalized:
        if item not in all_files and not (project_root / item).is_file():
            if item not in unresolved:
                unresolved.append(item)

    impacted = set(present_changed)
    queue = deque(present_changed)
    while queue:
        current = queue.popleft()
        for dependent in reverse_graph.get(current, ()):
            if dependent not in impacted:
                impacted.add(dependent)
                queue.append(dependent)

    tests = {item for item in impacted if _is_test_file(item)}
    changed_source_stems = {
        Path(item).stem.lower() for item in present_changed
        if item in source_files and not _is_test_file(item)
    }
    for known in source_files:
        if _is_test_file(known):
            stem = Path(known).stem.lower()
            if any(stem in {
                f"test_{changed}", f"{changed}_test", f"spec_{changed}",
                f"{changed}.test", f"{changed}.spec",
            } for changed in changed_source_stems):
                tests.add(known)

    return ImpactReport(
        root=str(project_root),
        changed_files=tuple(normalized),
        impacted_files=tuple(sorted(impacted)),
        recommended_tests=tuple(sorted(tests)),
        related_manifests=tuple(sorted(set(normalized) & manifests)),
        unresolved_files=tuple(sorted(set(unresolved))),
        files_scanned=files_scanned,
        truncated=truncated,
        languages_analyzed=tuple(sorted(analyzed_languages)),
        unsupported_files=tuple(sorted(unsupported)),
    )
