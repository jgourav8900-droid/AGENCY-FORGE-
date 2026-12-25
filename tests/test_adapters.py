import sqlite3
from pathlib import Path

import pytest

from agentforge.dbinspect import inspect_database, query_database
from agentforge.skills import list_agent_profiles, read_agent_profile
from agentforge.tasks import route_task
from agentforge.writing import review_writing


def test_sqlite_inspector_is_read_only_and_explains_select(tmp_path: Path, monkeypatch) -> None:
    database = tmp_path / "data.sqlite"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT)")
    monkeypatch.setenv("AF_TEST_DSN", str(database))
    result = inspect_database("sqlite", "AF_TEST_DSN", "SELECT * FROM users")
    assert result["read_only"] is True
    assert result["objects"][0]["name"] == "users"
    assert result["explain_plan"]
    with pytest.raises(ValueError, match="read query"):
        inspect_database("sqlite", "AF_TEST_DSN", "DELETE FROM users")
    with pytest.raises(sqlite3.OperationalError):
        with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as connection:
            connection.execute("DELETE FROM users")


def test_database_dsn_is_only_read_from_environment(monkeypatch) -> None:
    monkeypatch.delenv("AF_MISSING", raising=False)
    with pytest.raises(ValueError, match="environment variable"):
        inspect_database("postgres", "AF_MISSING")


def test_database_query_read_and_write_policy_gates(tmp_path: Path, monkeypatch) -> None:
    database = tmp_path / "data.sqlite"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE items (value TEXT)")
    monkeypatch.setenv("AF_QUERY_DSN", str(database))
    read = query_database("sqlite", "SELECT name FROM sqlite_master", "AF_QUERY_DSN", root=tmp_path)
    assert read["read_only"] is True
    with pytest.raises(ValueError, match="disabled by policy"):
        query_database(
            "sqlite",
            "INSERT INTO items VALUES ('x')",
            "AF_QUERY_DSN",
            write=True,
            approved=True,
            root=tmp_path,
        )
    policy = tmp_path / ".agentforge" / "policy.toml"
    policy.parent.mkdir()
    policy.write_text("[policy]\nallow_database_writes = true\n", encoding="utf-8")
    with pytest.raises(ValueError, match="--approve"):
        query_database(
            "sqlite", "INSERT INTO items VALUES ('x')", "AF_QUERY_DSN", write=True, root=tmp_path
        )
    write = query_database(
        "sqlite",
        "INSERT INTO items VALUES ('x')",
        "AF_QUERY_DSN",
        write=True,
        approved=True,
        root=tmp_path,
    )
    assert write["committed"] is True
    assert write["rows_affected"] == 1


def test_writing_review_returns_suggestions_without_editing(tmp_path: Path) -> None:
    source = tmp_path / "note.md"
    original = "This is really a very long sentence with enough words to make the point clearly and definitely add more words until it crosses the selected threshold for a suggestion in this local review output.\n"
    source.write_text(original, encoding="utf-8")
    report = review_writing(source)
    assert report["findings"]
    assert source.read_text(encoding="utf-8") == original


def test_builtin_personas_and_task_routing(tmp_path: Path) -> None:
    profiles = list_agent_profiles(tmp_path)
    assert any(item["id"] == "builtin:security" for item in profiles)
    assert "trust_note" in read_agent_profile(tmp_path, "builtin:qa")
    routed = route_task("debug a security regression", tmp_path)
    assert routed["skills"]
    assert routed["agent_profiles"]
    assert routed["execution"] == "advisory_only"
