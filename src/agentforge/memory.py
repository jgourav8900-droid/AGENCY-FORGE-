"""Explicit, project-local engineering memory backed by SQLite FTS5."""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _database(root: str | Path) -> Path:
    project = Path(root).resolve()
    directory = project / ".agentforge"
    if directory.is_symlink():
        raise ValueError("AgentForge state directory must not be a symlink.")
    directory.mkdir(parents=True, exist_ok=True)
    safe_directory = directory.resolve()
    if not safe_directory.is_relative_to(project):
        raise ValueError("AgentForge memory must stay inside the project root.")
    target = safe_directory / "memory.db"
    if target.is_symlink() or not target.resolve().is_relative_to(project):
        raise ValueError("AgentForge memory database must stay inside the project root.")
    return target


def _connect(root: str | Path) -> sqlite3.Connection:
    connection = sqlite3.connect(_database(root), timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute(
        "CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL, tags TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)"
    )
    connection.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(title, content, tags, content='memories', content_rowid='id')"
    )
    return connection


def add_memory(
    root: str | Path, title: str, content: str, tags: list[str] | None = None
) -> dict[str, Any]:
    title, content = title.strip(), content.strip()
    if not title or not content:
        raise ValueError("Memory title and content cannot be empty.")
    if len(title) > 200 or len(content) > 50_000:
        raise ValueError(
            "Memory title is limited to 200 characters and content to 50,000 characters."
        )
    clean_tags = sorted({tag.strip().lower()[:50] for tag in (tags or []) if tag.strip()})
    timestamp = datetime.now(timezone.utc).isoformat()
    with _connect(root) as connection:
        cursor = connection.execute(
            "INSERT INTO memories(title, content, tags, created_at) VALUES (?, ?, ?, ?)",
            (title, content, ", ".join(clean_tags), timestamp),
        )
        memory_id = cursor.lastrowid
        connection.execute(
            "INSERT INTO memories_fts(rowid, title, content, tags) VALUES (?, ?, ?, ?)",
            (memory_id, title, content, " ".join(clean_tags)),
        )
    return {
        "id": memory_id,
        "title": title,
        "content": content,
        "tags": clean_tags,
        "created_at": timestamp,
    }


def _row(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "title": row["title"],
        "content": row["content"],
        "tags": [tag for tag in row["tags"].split(", ") if tag],
        "created_at": row["created_at"],
    }


def list_memories(root: str | Path, limit: int = 20) -> list[dict[str, Any]]:
    limit = max(1, min(int(limit), 100))
    with _connect(root) as connection:
        rows = connection.execute(
            "SELECT id, title, content, tags, created_at FROM memories ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [_row(row) for row in rows]


def search_memories(root: str | Path, query: str, limit: int = 10) -> list[dict[str, Any]]:
    terms = re.findall(r"[\w]+", query, flags=re.UNICODE)
    if not terms:
        return []
    expression = " AND ".join(f'"{term.replace(chr(34), chr(34) * 2)}"*' for term in terms[:20])
    limit = max(1, min(int(limit), 100))
    with _connect(root) as connection:
        rows = connection.execute(
            "SELECT m.id, m.title, m.content, m.tags, m.created_at, bm25(memories_fts) AS score "
            "FROM memories_fts JOIN memories AS m ON m.id = memories_fts.rowid "
            "WHERE memories_fts MATCH ? ORDER BY score, m.id DESC LIMIT ?",
            (expression, limit),
        ).fetchall()
    return [_row(row) for row in rows]


def delete_memory(root: str | Path, memory_id: int, approved: bool = False) -> dict[str, Any]:
    if not approved:
        return {"deleted": False, "status": "approval_required", "id": memory_id}
    with _connect(root) as connection:
        row = connection.execute(
            "SELECT id, title, content, tags, created_at FROM memories WHERE id = ?", (memory_id,)
        ).fetchone()
        if row is None:
            return {"deleted": False, "status": "not_found", "id": memory_id}
        connection.execute(
            "INSERT INTO memories_fts(memories_fts, rowid, title, content, tags) VALUES ('delete', ?, ?, ?, ?)",
            (row["id"], row["title"], row["content"], row["tags"].replace(", ", " ")),
        )
        connection.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
    return {"deleted": True, "status": "deleted", "id": memory_id}
