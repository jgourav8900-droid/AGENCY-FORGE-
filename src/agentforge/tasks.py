"""Single-call task context packet assembled from local project evidence."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from .core import check_project, draft_plan, inspect_project, project_files, verification_plan
from .graph_index import load_graph, search_symbols
from .history import record
from .matching import normalize_terms
from .memory import search_memories
from .policy import check_commands
from .skills import list_agent_profiles, list_skills
from .workflows import plan_agent_workflow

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

# Domain signals make routing less sensitive to generic words shared by many
# descriptions (for example, "test" appears in CI and QA skills too).
SKILL_SIGNALS = {
    "builtin:tdd": {"tdd", "failing", "assertion", "test-driven"},
    "builtin:systematic-debug": {"debug", "debugging", "crash", "trace", "root-cause", "diagnose"},
    "builtin:code-review": {"pull-request", "pr", "diff", "review"},
    "builtin:security-audit": {
        "security",
        "auth",
        "authentication",
        "secret",
        "permission",
        "vulnerability",
        "injection",
    },
    "builtin:refactor": {"refactor", "refactoring", "restructure"},
    "builtin:api-design": {"api", "endpoint", "contract"},
    "builtin:documentation": {"readme", "documentation", "docs", "guide"},
    "builtin:performance": {"benchmark", "latency", "slow", "performance", "optimize"},
    "builtin:database-migration": {
        "database",
        "postgres",
        "sqlite",
        "sql",
        "schema",
        "migration",
        "transaction",
    },
    "builtin:ci-release": {"ci", "release", "publish", "pipeline", "github-actions"},
    "builtin:automation-devops/ci-pipeline": {"ci", "pipeline", "workflow", "build", "actions"},
    "builtin:automation-devops/deployment-gates": {"deployment", "approval-gate"},
    "builtin:automation-devops/docker-hardening": {"docker", "container"},
    "builtin:automation-devops/terraform-review": {"terraform", "infrastructure"},
    "builtin:automation-devops/secret-management": {"rotation", "secret-storage"},
    "builtin:security/supply-chain-audit": {
        "dependency",
        "dependencies",
        "supply",
        "chain",
        "sbom",
    },
    "builtin:security/static-analysis": {"semgrep", "codeql", "static-analysis"},
    "builtin:security/web-fuzzing": {"fuzz", "fuzzing", "ffuf"},
    "builtin:ui-design/accessibility-review": {"accessibility", "accessible", "a11y", "wcag"},
    "builtin:ui-design/frontend-performance": {"frontend", "web-vitals", "bundle-size"},
    "builtin:ui-design/responsive-layout": {"responsive", "mobile-layout"},
    "builtin:ui-design/visual-regression": {"visual", "screenshot"},
    "builtin:vibe-coding/mcp-builder": {"mcp", "tool-schema", "mcp-server"},
    "builtin:vibe-coding/playwright": {"playwright", "browser", "e2e"},
    "builtin:vibe-coding/get-shit-done": {"spec", "reviewable", "slices"},
    "builtin:vibe-coding/expo-skills": {"expo", "react-native", "ios"},
    "builtin:marketing/landing-page-copy": {"landing", "page", "copy"},
    "builtin:marketing/seo-review": {"seo", "search-ranking"},
    "builtin:video-editing/caption-accessibility": {"caption", "subtitles"},
    "builtin:video-editing/rough-cut-review": {"rough", "cut", "pacing"},
    "builtin:video-editing/storyboard": {"storyboard", "visual-sequence"},
    "builtin:voice-editing": {"voice", "narration", "transcript"},
}

AGENT_SIGNALS = {
    "builtin:architect": {
        "architecture",
        "design",
        "api",
        "system",
        "boundary",
        "interface",
        "service",
        "terraform",
        "infrastructure",
        "accessibility",
        "accessible",
        "react",
        "ui",
    },
    "builtin:database": {
        "database",
        "postgres",
        "sqlite",
        "sql",
        "schema",
        "migration",
        "transaction",
    },
    "builtin:documentation": {
        "documentation",
        "docs",
        "readme",
        "guide",
        "examples",
        "document",
        "voice",
        "narration",
        "transcript",
    },
    "builtin:implementer": {
        "implement",
        "build",
        "create",
        "feature",
        "refactor",
        "edit",
        "write",
        "marketing",
        "mcp",
        "storyboard",
        "coding",
        "slices",
    },
    "builtin:qa": {
        "test",
        "testing",
        "verify",
        "regression",
        "playwright",
        "coverage",
        "flaky",
        "review",
        "diff",
        "pull",
        "failing",
        "validation",
    },
    "builtin:release": {
        "release",
        "publish",
        "deploy",
        "ci",
        "pipeline",
        "package",
        "distribution",
    },
    "builtin:security": {
        "security",
        "auth",
        "secret",
        "permission",
        "vulnerability",
        "injection",
        "dependency",
    },
}


def _rank(items: list[dict[str, Any]], goal: str, *, domain: str = "skill") -> list[dict[str, Any]]:
    words = {word for word in normalize_terms(goal) if len(word) > 2}
    ranked = []
    for item in items:
        text = " ".join(
            str(item.get(k, "")) for k in ("name", "description", "category", "id")
        ).lower()
        hits = words.intersection(normalize_terms(text))
        target_signals = SKILL_SIGNALS if domain == "skill" else AGENT_SIGNALS
        signal_hits = words.intersection(target_signals.get(item.get("id", ""), set()))
        for label, hints in SKILL_HINTS.items():
            if item.get("name", "").lower() == label and words.intersection(hints):
                signal_hits.update(words.intersection(hints))
        if hits or signal_hits:
            ranked.append(
                {
                    **item,
                    "matched_terms": sorted(hits | signal_hits),
                    "match_count": len(hits) + 12 * len(signal_hits),
                    "_signal_count": len(signal_hits),
                }
            )
    return [
        {key: value for key, value in item.items() if key != "_signal_count"}
        for item in sorted(
            ranked, key=lambda x: (-x["match_count"], -x["_signal_count"], x["name"])
        )[:5]
    ]


def _route_items(
    goal: str, skills: list[dict[str, Any]], agents: list[dict[str, Any]]
) -> dict[str, Any]:
    return {
        "goal": goal.strip(),
        "skills": _rank(skills, goal, domain="skill"),
        "agent_profiles": _rank(agents, goal, domain="agent"),
        "execution": "advisory_only",
        "note": "Routing uses local names/descriptions and keyword hints. It recommends prompt files; it does not execute skills or spawn agents.",
    }


def route_task(goal: str, root: str | Path) -> dict[str, Any]:
    if not goal.strip():
        raise ValueError("Goal cannot be empty.")
    return _route_items(goal, list_skills(root), list_agent_profiles(root))


def prepare_task(goal: str, root: str | Path) -> dict[str, Any]:
    if not goal.strip():
        raise ValueError("Goal cannot be empty.")
    project = Path(root).resolve()
    files = project_files(project)
    overview = inspect_project(project, _files=files)
    checks = check_project(project, _files=files, _overview=overview)
    plan = verification_plan(project, _files=files, _overview=overview)
    policy = check_commands(project, plan["commands"])
    graph = load_graph(project)
    skills = list_skills(project)
    agents = list_agent_profiles(project)
    routing = _route_items(goal, skills, agents)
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
        "agent_workflow": plan_agent_workflow(goal, project, _profiles=agents),
        "verification": {
            **plan,
            "policy": {
                "allowed": policy["allowed"],
                "required_checks_missing": policy["required_checks_missing"],
                "disallowed_commands": policy["disallowed_commands"],
            },
        },
        "draft_plan": draft_plan(goal, project, _overview=overview),
        "graph_summary": {
            "languages": graph["languages"],
            "modules": len(graph["modules"]),
            "symbols": len(graph["symbols"]),
            "syntax_errors": len(graph["syntax_errors"]),
            "index": graph["index"],
        },
    }
    record(
        project,
        "prepare_task",
        "prepared",
        {
            "goal_digest": hashlib.sha256(goal.encode()).hexdigest()[:16],
            "file_count": overview["file_count"],
        },
    )
    return packet
