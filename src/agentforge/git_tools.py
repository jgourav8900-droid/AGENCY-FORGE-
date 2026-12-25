"""Read-only Git change summaries and static impact queries."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from .graph_index import impact_analysis, load_graph


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, timeout=20, check=False
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or "Git command failed.")
    return result.stdout


def changed_files(root: str | Path, base: str | None = None) -> dict[str, Any]:
    project = Path(root).resolve()
    if base:
        names = _git(
            project, "diff", "--name-only", "--diff-filter=ACDMRTUXB", f"{base}...HEAD"
        ).splitlines()
    else:
        names = []
        for args in (
            ("diff", "--name-only", "--diff-filter=ACDMRTUXB"),
            ("diff", "--cached", "--name-only", "--diff-filter=ACDMRTUXB"),
            ("ls-files", "--others", "--exclude-standard"),
        ):
            names.extend(_git(project, *args).splitlines())
    normalized = sorted(
        {
            name.replace("\\", "/")
            for name in names
            if name.strip()
            and not name.replace("\\", "/").startswith(".agentforge/history/")
            and not name.replace("\\", "/").startswith(".agentforge/graph.db")
        }
    )
    return {"root": str(project), "base": base, "files": normalized}


def diff_impact(root: str | Path, base: str | None = None) -> dict[str, Any]:
    project = Path(root).resolve()
    changes = changed_files(project, base)
    graph = load_graph(project)
    impacts = [impact_analysis(graph, file) for file in changes["files"]]
    affected = sorted({file for result in impacts for file in result["affected_files"]})
    calls = sum(len(result["callers"]) for result in impacts)
    importers = sum(len(result["importers"]) for result in impacts)
    return {
        **changes,
        "impacts": impacts,
        "affected_files": affected,
        "caller_edges": calls,
        "importer_edges": importers,
        "note": "Only current working tree and index changes are included without --base. Git rename and dynamic language relationships may be incomplete.",
    }


def pr_summary(root: str | Path, base: str | None = None) -> dict[str, Any]:
    project = Path(root).resolve()
    changes = changed_files(project, base)
    if base:
        diff = _git(project, "diff", "--no-ext-diff", "--unified=0", f"{base}...HEAD")
    else:
        head = subprocess.run(
            ["git", "-C", str(project), "rev-parse", "--verify", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
        if head.returncode == 0:
            diff = _git(project, "diff", "HEAD", "--no-ext-diff", "--unified=0")
        else:
            diff = (
                _git(project, "diff", "--cached", "--no-ext-diff", "--unified=0")
                + "\n"
                + _git(project, "diff", "--no-ext-diff", "--unified=0")
            )
    added = sum(line.startswith("+") and not line.startswith("+++") for line in diff.splitlines())
    removed = sum(line.startswith("-") and not line.startswith("---") for line in diff.splitlines())
    if not base:
        tracked = set(_git(project, "ls-files").splitlines())
        for relative in set(changes["files"]) - tracked:
            source = (project / relative).resolve()
            if source.is_relative_to(project) and source.is_file():
                added += len(source.read_text(encoding="utf-8", errors="replace").splitlines())
    sections = sorted({Path(name).suffix.lstrip(".") or "other" for name in changes["files"]})
    return {
        **changes,
        "files_changed": len(changes["files"]),
        "lines_added": added,
        "lines_removed": removed,
        "areas": sections,
        "summary": f"Changes touch {len(changes['files'])} files across {', '.join(sections) if sections else 'no detected areas'}. Review the listed diff before merging.",
        "review_checklist": [
            "Confirm behavior and compatibility for each changed file.",
            "Run focused tests and project verification.",
            "Check for secrets, generated files, and unrelated changes.",
        ],
        "note": "This is a factual local summary from Git diff metadata; it does not infer intent or generate review comments.",
    }
