"""Lightweight repository structure and stack inspection."""

from __future__ import annotations

import json
import os
import re
import tomllib
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path


DEFAULT_IGNORES = frozenset({
    ".git", ".venv", "venv", "node_modules", "__pycache__", ".yntkts",
    ".next", ".nuxt", ".svelte-kit", "dist", "build", "target", "coverage",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", "vendor",
})

LANGUAGE_BY_SUFFIX = {
    ".py": "Python", ".pyi": "Python",
    ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".mts": "TypeScript", ".cts": "TypeScript",
    ".go": "Go", ".rs": "Rust", ".java": "Java", ".kt": "Kotlin", ".kts": "Kotlin",
    ".cs": "C#", ".fs": "F#", ".rb": "Ruby", ".php": "PHP",
    ".swift": "Swift", ".c": "C", ".h": "C", ".cc": "C++", ".cpp": "C++",
    ".cxx": "C++", ".hpp": "C++", ".hh": "C++", ".dart": "Dart",
    ".ex": "Elixir", ".exs": "Elixir", ".erl": "Erlang", ".hrl": "Erlang",
    ".hs": "Haskell", ".lhs": "Haskell", ".lua": "Lua", ".r": "R",
    ".R": "R", ".jl": "Julia", ".scala": "Scala", ".sc": "Scala",
    ".sh": "Shell", ".bash": "Shell", ".zsh": "Shell", ".ps1": "PowerShell",
    ".sql": "SQL", ".html": "HTML", ".css": "CSS", ".scss": "SCSS",
    ".vue": "Vue", ".svelte": "Svelte",
}

MANIFEST_ECOSYSTEMS = {
    "pyproject.toml": "Python",
    "requirements.txt": "Python",
    "setup.py": "Python",
    "setup.cfg": "Python",
    "Pipfile": "Python",
    "package.json": "JavaScript / Node.js",
    "Cargo.toml": "Rust",
    "go.mod": "Go",
    "pom.xml": "Java / JVM",
    "build.gradle": "Java / JVM",
    "build.gradle.kts": "Java / JVM",
    "Gemfile": "Ruby",
    "composer.json": "PHP",
    "pubspec.yaml": "Dart / Flutter",
    "Package.swift": "Swift",
    "mix.exs": "Elixir",
}

PACKAGE_MANAGER_MARKERS = {
    "uv.lock": "uv",
    "poetry.lock": "Poetry",
    "pdm.lock": "PDM",
    "Pipfile.lock": "Pipenv",
    "requirements.txt": "pip",
    "pnpm-lock.yaml": "pnpm",
    "yarn.lock": "Yarn",
    "package-lock.json": "npm",
    "bun.lock": "Bun",
    "bun.lockb": "Bun",
    "Cargo.lock": "Cargo",
    "go.sum": "Go modules",
    "Gemfile.lock": "Bundler",
    "composer.lock": "Composer",
    "pubspec.lock": "Dart pub",
}

FRAMEWORK_DEPENDENCIES = {
    "next": "Next.js",
    "react": "React",
    "react-dom": "React",
    "vue": "Vue",
    "nuxt": "Nuxt",
    "svelte": "Svelte",
    "@sveltejs/kit": "SvelteKit",
    "@angular/core": "Angular",
    "express": "Express",
    "fastify": "Fastify",
    "hono": "Hono",
    "astro": "Astro",
    "vite": "Vite",
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "starlette": "Starlette",
    "streamlit": "Streamlit",
    "gradio": "Gradio",
    "pytest": "pytest",
    "celery": "Celery",
    "sqlalchemy": "SQLAlchemy",
}

MAX_MANIFEST_BYTES = 1_000_000


def _is_within(root: Path, candidate: Path) -> bool:
    try:
        return candidate.resolve().is_relative_to(root)
    except (OSError, RuntimeError):
        return False


@dataclass(frozen=True)
class ProjectProfile:
    root: str
    files_scanned: int
    truncated: bool
    languages: tuple[str, ...]
    ecosystems: tuple[str, ...]
    package_managers: tuple[str, ...]
    frameworks: tuple[str, ...]
    manifests: tuple[str, ...]
    top_level_entries: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _safe_manifest_text(path: Path) -> str:
    try:
        if path.stat().st_size > MAX_MANIFEST_BYTES:
            return ""
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _dependency_names(root: Path, manifest_paths: list[Path]) -> set[str]:
    names: set[str] = set()
    for path in manifest_paths:
        if path.name == "package.json":
            try:
                data = json.loads(_safe_manifest_text(path) or "{}")
            except json.JSONDecodeError:
                continue
            if not isinstance(data, dict):
                continue
            for group in ("dependencies", "devDependencies", "optionalDependencies"):
                values = data.get(group, {})
                if isinstance(values, dict):
                    names.update(str(name).lower() for name in values)
        elif path.name == "pyproject.toml":
            try:
                data = tomllib.loads(_safe_manifest_text(path))
            except (tomllib.TOMLDecodeError, TypeError):
                continue
            project = data.get("project", {})
            if not isinstance(project, dict):
                project = {}
            dependencies = project.get("dependencies", [])
            if isinstance(dependencies, list):
                for item in dependencies:
                    names.add(re.split(r"[<>=!~;\\s\\[]", str(item), maxsplit=1)[0].lower())
            optional = project.get("optional-dependencies", {})
            if isinstance(optional, dict):
                for entries in optional.values():
                    if isinstance(entries, list):
                        for item in entries:
                            names.add(re.split(r"[<>=!~;\\s\\[]", str(item), maxsplit=1)[0].lower())
            tool = data.get("tool", {})
            if not isinstance(tool, dict):
                tool = {}
            poetry_section = tool.get("poetry", {})
            if not isinstance(poetry_section, dict):
                poetry_section = {}
            poetry = poetry_section.get("dependencies", {})
            if isinstance(poetry, dict):
                names.update(str(name).lower() for name in poetry)
        elif path.name.startswith("requirements") and path.suffix == ".txt":
            for line in _safe_manifest_text(path).splitlines():
                line = line.strip()
                if not line or line.startswith(("#", "-", "http:", "https:")):
                    continue
                names.add(re.split(r"[<>=!~;\s\[]", line, maxsplit=1)[0].lower())
    return names


def inspect_project(
    root: str | Path = ".",
    *,
    max_files: int = 5_000,
    max_depth: int = 8,
    ignored_dirs: frozenset[str] = DEFAULT_IGNORES,
) -> ProjectProfile:
    """Inspect repository markers and source extensions without executing project code."""
    if max_files < 1:
        raise ValueError("max_files must be at least 1")
    if max_depth < 0:
        raise ValueError("max_depth cannot be negative")

    project_root = Path(root).resolve()
    if not project_root.is_dir():
        raise NotADirectoryError(project_root)

    language_counts: Counter[str] = Counter()
    manifest_paths: list[Path] = []
    marker_names: set[str] = set()
    files_scanned = 0
    truncated = False

    for current, directories, filenames in os.walk(project_root, followlinks=False):
        current_path = Path(current)
        try:
            depth = len(current_path.relative_to(project_root).parts)
        except ValueError:
            directories[:] = []
            continue

        directories[:] = [
            name for name in directories
            if name not in ignored_dirs and _is_within(project_root, current_path / name)
        ]
        if depth >= max_depth:
            directories[:] = []

        for filename in sorted(filenames):
            if files_scanned >= max_files:
                truncated = True
                break
            path = current_path / filename
            if not _is_within(project_root, path):
                continue

            files_scanned += 1
            marker_names.add(filename)
            language = LANGUAGE_BY_SUFFIX.get(path.suffix.lower())
            if language:
                language_counts[language] += 1
            if (
                filename in MANIFEST_ECOSYSTEMS
                or filename in PACKAGE_MANAGER_MARKERS
                or filename.startswith("requirements") and path.suffix == ".txt"
                or filename.endswith((".csproj", ".fsproj", ".sln"))
            ):
                manifest_paths.append(path)

        if truncated:
            break

    ecosystems = {
        MANIFEST_ECOSYSTEMS[name]
        for name in marker_names
        if name in MANIFEST_ECOSYSTEMS
    }
    if any(name.startswith("requirements") and name.endswith(".txt") for name in marker_names):
        ecosystems.add("Python")
    if any(name.endswith((".csproj", ".fsproj", ".sln")) for name in marker_names):
        ecosystems.add(".NET")

    package_managers = {
        PACKAGE_MANAGER_MARKERS[name]
        for name in marker_names
        if name in PACKAGE_MANAGER_MARKERS
    }
    if any(name.startswith("requirements") and name.endswith(".txt") for name in marker_names):
        package_managers.add("pip")
    if any(name.endswith((".csproj", ".fsproj", ".sln")) for name in marker_names):
        package_managers.add("dotnet")
    if "pyproject.toml" in marker_names and not package_managers:
        package_managers.add("pip-compatible")

    dependencies = _dependency_names(project_root, manifest_paths)
    frameworks = {
        label for dependency, label in FRAMEWORK_DEPENDENCIES.items()
        if dependency in dependencies
    }

    try:
        top_level = tuple(sorted(
            item.name for item in project_root.iterdir()
            if item.name not in ignored_dirs
        ))
    except OSError:
        top_level = ()

    return ProjectProfile(
        root=str(project_root),
        files_scanned=files_scanned,
        truncated=truncated,
        languages=tuple(
            name for name, _ in sorted(
                language_counts.items(), key=lambda item: (-item[1], item[0])
            )
        ),
        ecosystems=tuple(sorted(ecosystems)),
        package_managers=tuple(sorted(package_managers)),
        frameworks=tuple(sorted(frameworks)),
        manifests=tuple(sorted(
            path.relative_to(project_root).as_posix() for path in manifest_paths
        )),
        top_level_entries=top_level,
    )
