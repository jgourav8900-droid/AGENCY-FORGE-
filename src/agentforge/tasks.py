"""Single-call task context packet assembled from local project evidence."""
from __future__ import annotations
import hashlib
import re
from pathlib import Path
from typing import Any
from .core import check_project, draft_plan, inspect_project, verification_plan
from .graph_index import load_graph, search_symbols
from .history import record
from .skills import list_agent_profiles, list_skills
from .policy import check_commands
from .workflows import plan_agent_workflow
from .memory import search_memories

SKILL_HINTS = {
    "test-driven development": {"test", "tdd", "regression", "coverage"},
    "systematic debugging": {"debug", "bug", "failure", "broken", "crash", "trace"},
    "code review": {"review", "diff", "pull", "pr", "regression"},
    "security audit": {"security", "auth", "secret", "vulnerability", "permission"},
    "safe refactoring": {"refactor", "cleanup", "simplify", "restructure"},
    "api design": {"api", "endpoint", "interface", "contract"},
    "documentation": {"docs", "document", "readme", "guide"},
    "performance investigation": {"performance", "slow", "latency", "optimize", "benchmark"},
    "database migration": {"database", "schema", "migration", "sql", "postgres"},
    "ci and release": {"release", "publish", "deploy", "workflow", "pipeline"},
}


def _rank(items: list[dict[str, Any]], goal: str) -> list[dict[str, Any]]:
    words = {w.lower() for w in re.findall(r"[a-zA-Z0-9_]+", goal) if len(w) > 2}
    ranked = []
    for item in items:
        text = " ".join(str(item.get(k, "")) for k in ("name", "description", "category", "id")).lower()
        hits = set(words.intersection(set(re.findall(r"[a-z0-9_]+", text))))
        for label, hints in SKILL_HINTS.items():
            if item.get("name", "").lower() == label and words.intersection(hints):
                hits.update(words.intersection(hints))
        if hits:
            ranked.append({**item, "matched_terms": sorted(hits), "match_count": len(hits)})
    return sorted(ranked, key=lambda x: (-x["match_count"], x["name"]))[:5]


def route_task(goal: str, root: str | Path) -> dict[str, Any]:
    if not goal.strip():
        raise ValueError("Goal cannot be empty.")
    skills = _rank(list_skills(root), goal)
    agents = _rank(list_agent_profiles(root), goal)
    return {"goal": goal.strip(), "skills": skills, "agent_profiles": agents, "execution": "advisory_only", "note": "Routing uses local names/descriptions and keyword hints. It recommends prompt files; it does not execute skills or spawn agents."}


def prepare_task(goal: str, root: str | Path) -> dict[str, Any]:
    if not goal.strip():
        raise ValueError("Goal cannot be empty.")
    project = Path(root).resolve()
    overview = inspect_project(project)
    checks = check_project(project)
    plan = verification_plan(project)
    policy = check_commands(project, plan["commands"])
    graph = load_graph(project)
    routing = route_task(goal, project)
    try:
        related = search_symbols(project, goal, 12)["results"]
    except ValueError:
        related = []
    remembered = search_memories(project, goal, 5)
    packet = {
        "goal": goal.strip(),
        "project": overview,
        "relevant_symbols": related,
        "relevant_project_memory": remembered,
        "impact_note": "Use `agentforge graph --impact` for a static caller/importer estimate after reviewing a target symbol or file.",
        "checks": checks,
        "skill_matches": routing["skills"],
        "agent_matches": routing["agent_profiles"],
        "agent_workflow": plan_agent_workflow(goal, project),
        "verification": {**plan, "policy": {"allowed": policy["allowed"], "required_checks_missing": policy["required_checks_missing"], "disallowed_commands": policy["disallowed_commands"]}},
        "draft_plan": draft_plan(goal, project),
        "graph_summary": {"languages": graph["languages"], "modules": len(graph["modules"]), "symbols": len(graph["symbols"]), "syntax_errors": len(graph["syntax_errors"]), "index": graph["index"]},
    }
    record(project, "prepare_task", "prepared", {"goal_digest": hashlib.sha256(goal.encode()).hexdigest()[:16], "file_count": overview["file_count"]})
    return packet
