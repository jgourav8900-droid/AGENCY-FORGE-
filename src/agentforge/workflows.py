"""Host-neutral role workflow plans for multi-role project tasks."""
from __future__ import annotations
import re
from pathlib import Path
from typing import Any
from .skills import list_agent_profiles

ROLE_RULES = [
    ("builtin:architect", {"api", "design", "architecture", "refactor", "system", "migration"}, "Map affected components, dependencies, interfaces, assumptions, and acceptance criteria.", "A brief design and affected-file list."),
    ("builtin:implementer", set(), "Propose the smallest implementation consistent with the agreed design and project conventions.", "A focused change plan and implementation notes."),
    ("builtin:qa", {"test", "bug", "debug", "regression", "fix", "verify"}, "Identify acceptance tests, boundary cases, and the fastest useful verification sequence.", "A test matrix and verification result summary."),
    ("builtin:security", {"security", "auth", "permission", "secret", "input", "database", "sql"}, "Trace untrusted inputs, access controls, secrets, and side effects touched by the change.", "Evidence-based risks and required safeguards."),
    ("builtin:database", {"database", "postgres", "sql", "schema", "migration", "query"}, "Review schema, query behavior, transaction boundaries, compatibility, and rollback needs.", "A database change plan with safe verification."),
    ("builtin:documentation", {"docs", "documentation", "readme", "guide", "explain"}, "Check user-facing terminology, examples, setup steps, and claims against the implementation.", "A documentation update checklist."),
    ("builtin:release", {"release", "publish", "deploy", "pipeline", "ci"}, "Review versioning, build artifacts, workflow permissions, and release prerequisites.", "A release readiness checklist."),
]


def plan_agent_workflow(goal: str, root: str | Path) -> dict[str, Any]:
    if not goal.strip():
        raise ValueError("Goal cannot be empty.")
    words = set(re.findall(r"[a-z0-9_]+", goal.lower()))
    available = {item["id"]: item for item in list_agent_profiles(root)}
    selected = [rule for rule in ROLE_RULES if not rule[1] or words.intersection(rule[1])]
    roles = []
    for index, (profile_id, _, responsibility, deliverable) in enumerate(selected, 1):
        profile = available.get(profile_id, {"id": profile_id, "name": profile_id.removeprefix("builtin:"), "description": ""})
        roles.append({"step": index, "profile_id": profile_id, "role": profile["name"], "responsibility": responsibility, "deliverable": deliverable, "depends_on": [index - 1] if index > 1 else [], "handoff": f"Return the deliverable plus evidence and open questions for {goal.strip()!r}."})
    return {"goal": goal.strip(), "roles": roles, "mode": "host_orchestrated", "approval_gates": ["Review role outputs before implementation.", "Approve source edits and command execution.", "Require QA verification before completion."], "spawns_agents": False, "note": "AgentForge creates a coordinated role plan. The connected host may delegate these role cards to its agent runtime; AgentForge does not launch model agents itself."}
