"""Persistent, scoped project memory stored in SQLite."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from uuid import uuid4

from .safety import redact_secrets


class MemoryKind(StrEnum):
    CONVENTION = "convention"
    DECISION = "decision"
    ARCHITECTURE = "architecture"
    TASK = "task"
    NOTE = "note"


@dataclass(frozen=True)
class MemoryEntry:
    id: str
    kind: MemoryKind
    key: str
    value: str
    scope: str
    tags: tuple[str, ...]
    source: str
    created_at: str
    updated_at: str


class MemoryStore:
    """Small local memory store; secrets are rejected rather than persisted."""

    def __init__(self, database: str | Path) -> None:
        self.path = Path(database)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection, connection:
            connection.execute("""CREATE TABLE IF NOT EXISTS memories (
                id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                key TEXT NOT NULL,
                value TEXT NOT NULL,
                scope TEXT NOT NULL,
                tags TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(kind, key, scope)
            )""")
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_memories_scope_kind "
                "ON memories(scope, kind, updated_at)"
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def _validate_text(value: str, label: str, limit: int) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError(f"{label} cannot be empty")
        if len(normalized) > limit:
            raise ValueError(f"{label} exceeds {limit} characters")
        if redact_secrets(normalized) != normalized:
            raise ValueError(f"{label} appears to contain a secret; it was not stored")
        if re.search(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\bgh[pousr]_[A-Za-z0-9]{20,}\b", normalized):
            raise ValueError(f"{label} appears to contain a credential; it was not stored")
        return normalized

    @staticmethod
    def _entry(row: sqlite3.Row) -> MemoryEntry:
        return MemoryEntry(
            id=row["id"],
            kind=MemoryKind(row["kind"]),
            key=row["key"],
            value=row["value"],
            scope=row["scope"],
            tags=tuple(json.loads(row["tags"])),
            source=row["source"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def remember(
        self,
        kind: MemoryKind,
        key: str,
        value: str,
        *,
        scope: str = "project",
        tags: tuple[str, ...] = (),
        source: str = "",
    ) -> MemoryEntry:
        key = self._validate_text(key, "memory key", 200)
        value = self._validate_text(value, "memory value", 20_000)
        scope = self._validate_text(scope, "memory scope", 200)
        source = source.strip()
        if source and redact_secrets(source) != source:
            raise ValueError("memory source appears to contain a secret; it was not stored")
        if len(tags) > 32 or any(not tag.strip() or len(tag) > 64 for tag in tags):
            raise ValueError("tags must contain at most 32 non-empty values of 64 characters each")
        normalized_tags = tuple(dict.fromkeys(tag.strip() for tag in tags))
        with closing(self._connect()) as connection, connection:
            existing = connection.execute(
                "SELECT id FROM memories WHERE kind = ? AND key = ? AND scope = ?",
                (kind.value, key, scope),
            ).fetchone()
            memory_id = existing["id"] if existing else uuid4().hex[:16]
            connection.execute(
                """INSERT INTO memories(id, kind, key, value, scope, tags, source)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(kind, key, scope) DO UPDATE SET
                     value=excluded.value,
                     tags=excluded.tags,
                     source=excluded.source,
                     updated_at=CURRENT_TIMESTAMP""",
                (memory_id, kind.value, key, value, scope,
                 json.dumps(normalized_tags), source),
            )
            row = connection.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
        return self._entry(row)

    def get(self, kind: MemoryKind, key: str, *, scope: str = "project") -> MemoryEntry | None:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM memories WHERE kind = ? AND key = ? AND scope = ?",
                (kind.value, key, scope),
            ).fetchone()
        return self._entry(row) if row else None

    def list(
        self,
        *,
        scope: str = "project",
        kind: MemoryKind | None = None,
        limit: int = 100,
    ) -> list[MemoryEntry]:
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        query = "SELECT * FROM memories WHERE scope = ?"
        params: list[object] = [scope]
        if kind is not None:
            query += " AND kind = ?"
            params.append(kind.value)
        query += " ORDER BY updated_at DESC, id LIMIT ?"
        params.append(limit)
        with closing(self._connect()) as connection:
            rows = connection.execute(query, params).fetchall()
        return [self._entry(row) for row in rows]

    def search(
        self,
        query: str,
        *,
        scope: str = "project",
        kind: MemoryKind | None = None,
        limit: int = 100,
    ) -> list[MemoryEntry]:
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        term = query.strip()
        if not term:
            return self.list(scope=scope, kind=kind, limit=limit)
        escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        sql = (
            "SELECT * FROM memories WHERE scope = ? "
            "AND (key LIKE ? ESCAPE '\\\\' OR value LIKE ? ESCAPE '\\\\')"
        )
        params: list[object] = [scope, f"%{escaped}%", f"%{escaped}%"]
        if kind is not None:
            sql += " AND kind = ?"
            params.append(kind.value)
        sql += " ORDER BY updated_at DESC, id LIMIT ?"
        params.append(limit)
        with closing(self._connect()) as connection:
            rows = connection.execute(sql, params).fetchall()
        return [self._entry(row) for row in rows]

    def forget(self, kind: MemoryKind, key: str, *, scope: str = "project") -> bool:
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                "DELETE FROM memories WHERE kind = ? AND key = ? AND scope = ?",
                (kind.value, key, scope),
            )
            return cursor.rowcount > 0
