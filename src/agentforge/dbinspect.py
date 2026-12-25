"""Read-only schema and query-plan inspection for SQLite and PostgreSQL."""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from .policy import load_policy


def inspect_database(
    engine: str, dsn_env: str = "AGENTFORGE_DSN", explain: str | None = None
) -> dict[str, Any]:
    if not dsn_env.isidentifier():
        raise ValueError("DSN environment variable name must be a valid identifier.")
    dsn = os.environ.get(dsn_env)
    if not dsn:
        raise ValueError(
            f"Set the {dsn_env} environment variable; credentials are not accepted as arguments."
        )
    if explain and not explain.lstrip().lower().startswith(("select", "with")):
        raise ValueError("Explain-plan input must be a read query (SELECT or WITH).")
    try:
        if engine == "sqlite":
            path = Path(dsn).expanduser().resolve()
            if not path.is_file():
                raise ValueError("SQLite database file does not exist.")
            uri = path.as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True, timeout=5)) as connection:
                connection.execute("PRAGMA query_only=ON")
                tables = connection.execute(
                    "SELECT name, type, sql FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY type,name LIMIT 500"
                ).fetchall()
                plan = (
                    connection.execute("EXPLAIN QUERY PLAN " + explain).fetchall()
                    if explain
                    else []
                )
            return {
                "engine": engine,
                "read_only": True,
                "objects": [
                    {"name": row[0], "type": row[1], "definition": row[2]} for row in tables
                ],
                "explain_plan": [list(row) for row in plan],
            }
        if engine == "postgres":
            try:
                import psycopg
            except ImportError as exc:
                raise ValueError("Install the optional postgres extra.") from exc
            with psycopg.connect(
                dsn, options="-c default_transaction_read_only=on", connect_timeout=5
            ) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SET TRANSACTION READ ONLY")
                    cursor.execute(
                        "SELECT table_schema, table_name, table_type FROM information_schema.tables WHERE table_schema NOT IN ('pg_catalog','information_schema') ORDER BY table_schema,table_name LIMIT 500"
                    )
                    objects = [
                        {"schema": row[0], "name": row[1], "type": row[2]}
                        for row in cursor.fetchall()
                    ]
                    plan = []
                    if explain:
                        cursor.execute("EXPLAIN " + explain)
                        plan = [row[0] for row in cursor.fetchall()]
            return {"engine": engine, "read_only": True, "objects": objects, "explain_plan": plan}
    except ValueError:
        raise
    except Exception as exc:
        # Driver errors may echo connection details; keep DSNs out of returned text.
        raise ValueError(f"Read-only {engine} inspection failed ({type(exc).__name__}).") from None
    raise ValueError("Supported database engines are sqlite and postgres.")


def query_database(
    engine: str,
    sql: str,
    dsn_env: str = "AGENTFORGE_DSN",
    *,
    write: bool = False,
    approved: bool = False,
    root: str | Path = ".",
) -> dict[str, Any]:
    """Run one bounded read query, or one explicitly approved policy-authorized write."""
    if not dsn_env.isidentifier():
        raise ValueError("DSN environment variable name must be a valid identifier.")
    dsn = os.environ.get(dsn_env)
    if not dsn:
        raise ValueError(
            f"Set the {dsn_env} environment variable; credentials are not accepted as arguments."
        )
    statement = sql.strip().rstrip(";").strip()
    if not statement or ";" in statement:
        raise ValueError("Provide exactly one SQL statement without embedded semicolons.")
    match = __import__("re").match(
        r"(?:--[^\n]*\n|/\*.*?\*/\s*)*([a-z]+)", statement, __import__("re").I | __import__("re").S
    )
    verb = match.group(1).lower() if match else ""
    read_verbs = {"select", "with"}
    write_verbs = {"insert", "update", "delete", "merge", "create", "alter", "drop", "truncate"}
    if not write and verb not in read_verbs:
        raise ValueError("Read-only queries must begin with SELECT or WITH.")
    if write:
        if verb not in write_verbs:
            raise ValueError(
                "Write mode accepts only INSERT, UPDATE, DELETE, MERGE, or schema change statements."
            )
        policy = load_policy(root)
        if not policy["allow_database_writes"]:
            raise ValueError(
                "Database writes are disabled by policy; set allow_database_writes=true to opt in."
            )
        if policy["require_approval"] and not approved:
            raise ValueError("Database write requires the explicit --approve flag.")
    try:
        if engine == "sqlite":
            path = Path(dsn).expanduser().resolve()
            if not path.is_file():
                raise ValueError("SQLite database file does not exist.")
            uri = str(path) if write else path.as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=not write, timeout=5)) as connection:
                if write:
                    connection.execute("PRAGMA foreign_keys=ON")
                    connection.execute("BEGIN IMMEDIATE")
                else:
                    connection.execute("PRAGMA query_only=ON")
                cursor = connection.execute(statement)
                columns = [item[0] for item in cursor.description] if cursor.description else []
                rows = cursor.fetchmany(201) if columns else []
                if write:
                    connection.commit()
                return {
                    "engine": engine,
                    "read_only": not write,
                    "committed": write,
                    "columns": columns,
                    "rows": [list(row) for row in rows[:200]],
                    "truncated": len(rows) > 200,
                    "rows_affected": max(cursor.rowcount, 0),
                }
        if engine == "postgres":
            try:
                import psycopg
            except ImportError as exc:
                raise ValueError("Install the optional postgres extra.") from exc
            options = "" if write else "-c default_transaction_read_only=on"
            with psycopg.connect(dsn, options=options, connect_timeout=5) as connection:
                with connection.cursor() as pg_cursor:
                    if not write:
                        pg_cursor.execute("SET TRANSACTION READ ONLY")
                    pg_cursor.execute(statement)
                    columns = (
                        [str(getattr(item, "name", item[0])) for item in pg_cursor.description]
                        if pg_cursor.description
                        else []
                    )
                    rows = pg_cursor.fetchmany(201) if columns else []
                    return {
                        "engine": engine,
                        "read_only": not write,
                        "committed": write,
                        "columns": columns,
                        "rows": [
                            [
                                str(value)
                                if not isinstance(value, (str, int, float, bool, type(None)))
                                else value
                                for value in row
                            ]
                            for row in rows[:200]
                        ],
                        "truncated": len(rows) > 200,
                        "rows_affected": max(pg_cursor.rowcount, 0),
                    }
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Database query failed ({type(exc).__name__}).") from None
    raise ValueError("Supported database engines are sqlite and postgres.")
