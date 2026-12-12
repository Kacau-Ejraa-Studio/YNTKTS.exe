"""Configuration loading with safe defaults."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .models import Mode


@dataclass(frozen=True)
class Config:
    mode: Mode = Mode.BALANCED
    max_workers: int = 3
    database: str = ".yntkts/tasks.sqlite3"
    memory_database: str = ".yntkts/memory.sqlite3"


def load_config(path: Path | None = None) -> Config:
    config_path = path or Path(".yntkts/config.toml")
    data: dict = {}
    if config_path.is_file():
        with config_path.open("rb") as handle:
            data = tomllib.load(handle)
    section = data.get("yntkts", {})
    mode = Mode(section.get("mode", os.getenv("YNTKTS_MODE", "balanced")))
    workers = int(section.get("max_workers", 3))
    if not 1 <= workers <= 16:
        raise ValueError("max_workers must be between 1 and 16")
    database = str(section.get("database", ".yntkts/tasks.sqlite3"))
    if not database.strip():
        raise ValueError("database path cannot be empty")
    memory_database = str(section.get("memory_database", ".yntkts/memory.sqlite3"))
    if not memory_database.strip():
        raise ValueError("memory_database path cannot be empty")
    return Config(
        mode=mode,
        max_workers=workers,
        database=database,
        memory_database=memory_database,
    )
