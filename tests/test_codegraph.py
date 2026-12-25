from pathlib import Path

import pytest

from agentforge.codegraph import build_code_graph, build_python_graph, find_callers
from agentforge.graph_index import impact_analysis, load_graph, search_symbols
from agentforge.tasks import prepare_task


def test_graph_index_rejects_database_symlink(tmp_path: Path) -> None:
    project = tmp_path / "project"
    external = tmp_path / "external.db"
    project.mkdir()
    data = project / ".agentforge"
    data.mkdir()
    external.write_bytes(b"external database sentinel")
    try:
        (data / "graph.db").symlink_to(external)
    except OSError as exc:
        pytest.skip(f"Symlink creation is unavailable: {exc}")

    with pytest.raises(ValueError, match="must not be a symlink"):
        load_graph(project)
    assert external.read_bytes() == b"external database sentinel"


def test_prepare_task_reuses_file_inventory_for_checks_and_planning(
    tmp_path: Path, monkeypatch
) -> None:
    import agentforge.graph_index as graph_index_module
    import agentforge.tasks as tasks_module

    (tmp_path / "app.py").write_text("def save(): return True\n", encoding="utf-8")
    scans = []
    task_scan = tasks_module.project_files
    graph_scan = graph_index_module.project_files

    def count_task(root):
        scans.append("context")
        return task_scan(root)

    def count_graph(root):
        scans.append("graph")
        return graph_scan(root)

    monkeypatch.setattr(tasks_module, "project_files", count_task)
    monkeypatch.setattr(graph_index_module, "project_files", count_graph)

    prepare_task("review save", tmp_path)

    assert scans == ["context", "graph"]


def test_graph_maps_symbols_imports_and_static_callers(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text(
        "from helpers import normalize\n\ndef run(value):\n    return normalize(value)\n",
        encoding="utf-8",
    )
    (tmp_path / "helpers.py").write_text(
        "def normalize(value):\n    return value.strip()\n", encoding="utf-8"
    )

    graph = build_python_graph(tmp_path)
    callers = find_callers(tmp_path, "normalize")

    assert len(graph["modules"]) == 2
    assert {item["name"] for item in graph["symbols"]} == {"run", "normalize"}
    assert graph["imports"][0]["imports"] == "helpers"
    assert graph["calls"][0]["callee"] == "normalize"
    assert graph["calls"][0]["resolution"] == "unique"
    assert callers["callers"][0]["caller"].endswith("::run")


def test_graph_reports_syntax_errors_without_crashing(tmp_path: Path) -> None:
    (tmp_path / "broken.py").write_text("def broken(:\n", encoding="utf-8")

    graph = build_python_graph(tmp_path)

    assert graph["syntax_errors"][0]["file"] == "broken.py"
    assert graph["syntax_errors"][0]["line"] == 1


def test_graph_skips_oversized_source(tmp_path: Path) -> None:
    source = tmp_path / "large.py"
    source.write_text("#" + ("x" * 2_000_000), encoding="utf-8")

    graph = build_python_graph(tmp_path)

    assert graph["skipped_files"][0]["file"] == "large.py"
    assert graph["symbols"] == []


def test_incremental_index_search_impact_and_task_packet(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text(
        'def normalize(value):\n    """Clean input text."""\n    return value.strip()\n',
        encoding="utf-8",
    )
    (tmp_path / "b.py").write_text(
        "from a import normalize\ndef run(x):\n    return normalize(x)\n", encoding="utf-8"
    )
    first = load_graph(tmp_path)
    assert first["index"]["indexed"] == 2
    assert load_graph(tmp_path)["index"]["reused"] == 2
    assert search_symbols(tmp_path, "normalize")["results"]
    impact = impact_analysis(first, "normalize")
    assert "b.py" in impact["affected_files"]
    packet = prepare_task("normalize input", tmp_path)
    assert packet["goal"] == "normalize input"
    assert (tmp_path / ".agentforge" / "history" / "events.jsonl").exists()


def test_multilanguage_graph_records_unavailable_optional_parser(tmp_path: Path) -> None:
    (tmp_path / "main.js").write_text(
        "export function run() { return normalize('x'); }\n", encoding="utf-8"
    )
    graph = build_code_graph(tmp_path)
    if graph["unavailable_files"]:
        assert graph["unavailable_files"][0]["file"] == "main.js"
    else:
        assert graph["languages"] == ["javascript"]
        assert {item["name"] for item in graph["symbols"]} == {"run"}
        assert graph["calls"][0]["callee"] == "normalize"
