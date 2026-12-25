"""Incremental, local SQLite storage for syntax graph records."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .codegraph import LANGUAGE_BY_EXTENSION, parse_code_file
from .core import project_files


def _is_link(path: Path) -> bool:
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or bool(is_junction and is_junction())


def _db_path(root: Path, *, create: bool = True) -> Path:
    project = root.resolve()
    base = project / ".agentforge"
    if _is_link(base):
        raise ValueError("AgentForge data directory must not be a symlink.")
    if create:
        base.mkdir(parents=True, exist_ok=True)
    elif not base.exists():
        return base / "graph.db"
    if not base.is_dir():
        raise ValueError("AgentForge data path must be a directory.")
    resolved = base.resolve()
    if not resolved.is_relative_to(project):
        raise ValueError("AgentForge data directory must remain inside the project root.")
    target = resolved / "graph.db"
    if _is_link(target):
        raise ValueError("Graph database must not be a symlink.")
    if target.exists() and not target.resolve().is_relative_to(project):
        raise ValueError("Graph database must remain inside the project root.")
    for suffix in ("-wal", "-shm", "-journal"):
        if _is_link(Path(str(target) + suffix)):
            raise ValueError("Graph database sidecar files must not be symlinks.")
    return target


def _connect(path: Path) -> sqlite3.Connection:
    expected = _db_path(path.parent.parent)
    if path != expected:
        raise ValueError("Graph database path does not match the project-local index path.")
    db = sqlite3.connect(path, timeout=10)
    db.execute("PRAGMA busy_timeout=10000")
    db.execute(
        "CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, digest TEXT NOT NULL, data TEXT NOT NULL)"
    )
    db.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS symbol_fts USING fts5(path UNINDEXED, symbol_id UNINDEXED, name, qualified_name, docstring)"
    )
    return db


@contextmanager
def _database(path: Path):
    db = _connect(path)
    try:
        with db:
            yield db
    finally:
        db.close()


def index_graph(root: str | Path) -> dict[str, Any]:
    project = Path(root).resolve()
    if not project.is_dir():
        raise ValueError(f"Project directory does not exist: {project}")
    files = [p for p in project_files(project) if p.suffix.lower() in LANGUAGE_BY_EXTENSION]
    db_path = _db_path(project)
    parser_cache: dict[str, Any] = {}
    indexed = reused = 0
    with _database(db_path) as db:
        existing = {
            row[0]: (row[1], row[2]) for row in db.execute("SELECT path,digest,data FROM files")
        }
        present: set[str] = set()
        for file in files[:1000]:
            rel = file.relative_to(project).as_posix()
            raw = file.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            present.add(rel)
            cached = existing.get(rel)
            if cached and cached[0] == digest:
                reused += 1
                continue
            # parse_code_file reads the same file after hashing; digest validation below catches races.
            data = parse_code_file(project, file, parser_cache)
            after = hashlib.sha256(file.read_bytes()).hexdigest()
            if after != digest:
                raise ValueError(f"Source changed while indexing; retry: {rel}")
            db.execute(
                "INSERT OR REPLACE INTO files(path,digest,data) VALUES(?,?,?)",
                (rel, digest, json.dumps(data)),
            )
            db.execute("DELETE FROM symbol_fts WHERE path=?", (rel,))
            for symbol in data.get("symbols", []):
                db.execute(
                    "INSERT INTO symbol_fts(path,symbol_id,name,qualified_name,docstring) VALUES(?,?,?,?,?)",
                    (
                        rel,
                        symbol["id"],
                        symbol["name"],
                        symbol["qualified_name"],
                        symbol.get("docstring", ""),
                    ),
                )
            indexed += 1
        removed = set(existing) - present
        for rel in removed:
            db.execute("DELETE FROM files WHERE path=?", (rel,))
            db.execute("DELETE FROM symbol_fts WHERE path=?", (rel,))
    return {
        "root": str(project),
        "database": str(db_path),
        "indexed": indexed,
        "reused": reused,
        "removed": len(removed),
        "files_seen": len(present),
    }


def load_graph(root: str | Path, update: bool = True) -> dict[str, Any]:
    project = Path(root).resolve()
    if update:
        status = index_graph(project)
    else:
        path = _db_path(project, create=False)
        if not path.is_file():
            raise ValueError("No graph index exists; run `agentforge graph` first.")
        status = {"database": str(path), "indexed": 0, "reused": 0, "removed": 0}
    db_path = Path(status["database"])
    graph: dict[str, Any] = {
        "root": str(project),
        "modules": [],
        "symbols": [],
        "imports": [],
        "calls": [],
        "syntax_errors": [],
        "skipped_files": [],
        "unavailable_files": [],
        "languages": [],
        "truncated": False,
        "index": status,
    }
    with _database(db_path) as db:
        for rel, raw in db.execute("SELECT path,data FROM files ORDER BY path"):
            data = json.loads(raw)
            graph["modules"].extend(data.get("modules", []))
            for key in (
                "symbols",
                "imports",
                "calls",
                "syntax_errors",
                "skipped_files",
                "unavailable_files",
            ):
                graph[key].extend(data.get(key, []))
            language = data.get("language")
            if language and data.get("modules") and language not in graph["languages"]:
                graph["languages"].append(language)
        candidates: dict[str, list[str]] = {}
        for sym in graph["symbols"]:
            candidates.setdefault(sym["name"], []).append(sym["id"])
        for edge in graph["calls"]:
            matches = candidates.get(edge["callee"].rsplit(".", 1)[-1], [])
            edge["resolved_to"] = matches[0] if len(matches) == 1 else None
            edge["resolution"] = (
                "unique"
                if len(matches) == 1
                else ("ambiguous" if len(matches) > 1 else "external_or_dynamic")
            )
    graph["note"] = (
        "Static syntax evidence only; dynamic dispatch and generated code may be missed. Tree-sitter grammar downloads may be needed on first use."
    )
    return graph


def search_symbols(root: str | Path, query: str, limit: int = 20) -> dict[str, Any]:
    if not query.strip():
        raise ValueError("Search query cannot be empty.")
    project = Path(root).resolve()
    path = _db_path(project, create=False)
    if not path.is_file():
        raise ValueError("No graph index exists; run `agentforge graph` first.")
    terms = [word.replace('"', '""') for word in query.split()]
    match = " AND ".join(f'"{word}"*' for word in terms)
    with _database(path) as db:
        rows = db.execute(
            "SELECT path,symbol_id,name,qualified_name,docstring,bm25(symbol_fts) FROM symbol_fts WHERE symbol_fts MATCH ? ORDER BY bm25(symbol_fts) LIMIT ?",
            (match, max(1, min(limit, 100))),
        ).fetchall()
    return {
        "query": query,
        "results": [
            {
                "file": r[0],
                "id": r[1],
                "name": r[2],
                "qualified_name": r[3],
                "docstring": r[4],
                "score": r[5],
            }
            for r in rows
        ],
        "note": "Local SQLite FTS token search over indexed symbol names and docstrings; no embeddings or network calls.",
    }


def impact_analysis(graph: dict[str, Any], target: str) -> dict[str, Any]:
    if not target.strip():
        raise ValueError("Impact target cannot be empty.")
    modules = set(graph["modules"])
    matched = [
        s["id"] for s in graph["symbols"] if target in {s["id"], s["name"], s["qualified_name"]}
    ]
    files = {m for m in modules if target == m or target in m}
    if matched:
        files.update(s["id"].split("::", 1)[0] for s in graph["symbols"] if s["id"] in matched)
    affected_symbols = set(matched)
    queue = list(matched)
    direct_calls = []
    while queue:
        callee = queue.pop(0)
        for edge in graph["calls"]:
            if edge.get("resolved_to") == callee:
                if edge not in direct_calls:
                    direct_calls.append(edge)
                caller = edge["caller"]
                if caller != edge.get("module") and caller not in affected_symbols:
                    affected_symbols.add(caller)
                    queue.append(caller)
                files.add(caller.split("::", 1)[0])
    target_modules = {m for m in files if m in modules}
    import_keys = {m.rsplit(".", 1)[0].replace("/", ".") for m in target_modules}
    import_keys.update(m.rsplit("/", 1)[-1].rsplit(".", 1)[0] for m in target_modules)
    importers = [
        edge
        for edge in graph["imports"]
        if any(
            key and key in edge["imports"].replace("\\", "/").replace("/", ".")
            for key in import_keys
        )
    ]
    if not matched and not files:
        return {
            "target": target,
            "matched_symbols": [],
            "affected_files": [],
            "callers": [],
            "importers": [],
            "confidence": "no_match",
        }
    return {
        "target": target,
        "matched_symbols": matched,
        "affected_files": sorted(files | {e["module"] for e in importers}),
        "callers": direct_calls,
        "importers": importers,
        "confidence": "static_estimate",
        "note": "Call resolution is heuristic and may miss dynamic dispatch, aliases, reflection, and generated code.",
    }
