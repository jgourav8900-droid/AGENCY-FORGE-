"""Host-neutral role workflow plans for multi-role project tasks."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .matching import normalize_terms
from .skills import list_agent_profiles

ROLE_RULES = [
    (
        "builtin:architect",
        {
            "api",
            "endpoint",
            "design",
            "architecture",
            "refactor",
            "system",
            "migration",
            "service",
            "interface",
            "plan",
            "structure",
            "performance",
        },
        "Map affected components, dependencies, interfaces, assumptions, and acceptance criteria.",
        "A brief design and affected-file list.",
    ),
    (
        "builtin:implementer",
        set(),
        "Propose the smallest implementation consistent with the agreed design and project conventions.",
        "A focused change plan and implementation notes.",
    ),
    (
        "builtin:qa",
        {
            "test",
            "check",
            "bug",
            "debug",
            "regression",
            "fix",
            "verify",
            "browser",
            "playwright",
            "e2e",
            "failure",
        },
        "Identify acceptance tests, boundary cases, and the fastest useful verification sequence.",
        "A test matrix and verification result summary.",
    ),
    (
        "builtin:security",
        {
            "security",
            "permission",
            "secret",
            "input",
            "database",
            "sql",
            "vulnerability",
            "threat",
            "fuzz",
            "scan",
            "supply",
            "dependency",
            "injection",
            "xss",
            "csrf",
        },
        "Trace untrusted inputs, access controls, secrets, and side effects touched by the change.",
        "Evidence-based risks and required safeguards.",
    ),
    (
        "builtin:database",
        {"database", "postgres", "sql", "schema", "migration", "query", "storage", "transaction"},
        "Review schema, query behavior, transaction boundaries, compatibility, and rollback needs.",
        "A database change plan with safe verification.",
    ),
    (
        "builtin:documentation",
        {"docs", "readme", "guide", "explain", "content", "copy", "documentation"},
        "Check user-facing terminology, examples, setup steps, and claims against the implementation.",
        "A documentation update checklist.",
    ),
    (
        "builtin:release",
        {
            "release",
            "publish",
            "deploy",
            "pipeline",
            "ci",
            "build",
            "package",
            "distribution",
            "docker",
            "terraform",
        },
        "Review versioning, build artifacts, workflow permissions, and release prerequisites.",
        "A release readiness checklist.",
    ),
]


def plan_agent_workflow(
    goal: str, root: str | Path, *, _profiles: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    if not goal.strip():
        raise ValueError("Goal cannot be empty.")
    words = normalize_terms(goal)
    available = {
        item["id"]: item for item in (list_agent_profiles(root) if _profiles is None else _profiles)
    }
    selected = [rule for rule in ROLE_RULES if not rule[1] or words.intersection(rule[1])]

    by_id = {rule[0]: rule for rule in selected}
    matched_terms = {
        profile_id: sorted(words.intersection(keywords)) for profile_id, keywords, _, _ in selected
    }
    stop_words = {
        "about",
        "after",
        "also",
        "and",
        "before",
        "code",
        "from",
        "help",
        "improve",
        "make",
        "project",
        "review",
        "should",
        "this",
        "with",
        "work",
    }
    custom_rules: list[tuple[str, set[str], str, str]] = []
    for profile_id, profile in available.items():
        if profile_id.startswith("builtin:"):
            continue
        name_terms = normalize_terms(f"{profile.get('name', '')} {profile_id}") - stop_words
        description_terms = normalize_terms(profile.get("description", "")) - stop_words
        direct_hits = words.intersection(name_terms)
        description_hits = words.intersection(description_terms)
        hits = direct_hits or (description_hits if len(description_hits) >= 2 else set())
        if hits:
            custom_rules.append(
                (
                    profile_id,
                    set(),
                    "Apply this project specialist's guidance to the goal and identify concrete risks, checks, and decisions.",
                    "A specialist review with evidence, unresolved questions, and next steps.",
                )
            )
            matched_terms[profile_id] = sorted(hits)
    analysis = [rule for rule in selected if rule[0] not in {"builtin:implementer", "builtin:qa"}]
    analysis.extend(custom_rules)
    review = [next(rule for rule in ROLE_RULES if rule[0] == "builtin:qa")]
    review.extend(
        by_id[profile_id]
        for profile_id in (
            "builtin:security",
            "builtin:database",
            "builtin:documentation",
            "builtin:release",
        )
        if profile_id in by_id
    )
    review.extend(custom_rules)
    phases: list[tuple[str, str, list[tuple[str, set[str], str, str]]]] = []
    if analysis:
        phases.append(("analysis", "parallel", analysis))
    phases.append(
        (
            "implementation",
            "sequential",
            [next(rule for rule in ROLE_RULES if rule[0] == "builtin:implementer")],
        )
    )
    phases.append(("review", "parallel", review))

    roles: list[dict[str, Any]] = []
    stages: list[dict[str, Any]] = []
    implementation_step: int | None = None
    previous_stage: str | None = None
    for stage_id, mode, rules in phases:
        stage_steps: list[int] = []
        for profile_id, _, responsibility, deliverable in rules:
            step = len(roles) + 1
            if stage_id == "implementation":
                dependency_steps = list(range(1, step)) if analysis else []
                implementation_step = step
                role_id = "implementer"
            elif stage_id == "review":
                dependency_steps = [implementation_step] if implementation_step else []
                role_base = (
                    profile_id.removeprefix("builtin:")
                    if profile_id.startswith("builtin:")
                    else "custom-" + re.sub(r"[^a-z0-9]+", "-", profile_id.lower()).strip("-")
                )
                role_id = role_base + "-review"
            else:
                dependency_steps = []
                role_base = (
                    profile_id.removeprefix("builtin:")
                    if profile_id.startswith("builtin:")
                    else "custom-" + re.sub(r"[^a-z0-9]+", "-", profile_id.lower()).strip("-")
                )
                role_id = role_base + "-analysis"
            profile = available.get(
                profile_id,
                {"id": profile_id, "name": profile_id.removeprefix("builtin:"), "description": ""},
            )
            roles.append(
                {
                    "step": step,
                    "role_id": role_id,
                    "stage": stage_id,
                    "parallel_group": stage_id if mode == "parallel" else None,
                    "profile_id": profile_id,
                    "role": profile["name"],
                    "matched_terms": matched_terms.get(profile_id, []),
                    "responsibility": responsibility,
                    "deliverable": deliverable,
                    "depends_on": dependency_steps,
                    "handoff": f"Return the deliverable plus evidence and open questions for {goal.strip()!r}.",
                }
            )
            stage_steps.append(step)
        stage = {
            "id": stage_id,
            "mode": mode,
            "role_steps": stage_steps,
            "depends_on": [previous_stage] if previous_stage else [],
        }
        if stage_id == "analysis":
            stage["complete_when"] = "All independent design and risk notes are returned."
        elif stage_id == "implementation":
            stage["complete_when"] = "A focused change is made and its diff is ready for review."
        else:
            stage["complete_when"] = (
                "QA and selected specialist reviews return evidence and unresolved issues."
            )
        stages.append(stage)
        previous_stage = stage_id

    # Every specialist review follows the implementation stage, even when analysis was omitted.
    review_stage = next(stage for stage in stages if stage["id"] == "review")
    review_stage["depends_on"] = ["implementation"]
    analysis_steps: list[int] = next(
        (stage["role_steps"] for stage in stages if stage["id"] == "analysis"), []
    )
    implementation_stage = next(stage for stage in stages if stage["id"] == "implementation")
    implementation_stage["depends_on"] = ["analysis"] if analysis_steps else []

    return {
        "goal": goal.strip(),
        "roles": roles,
        "stages": stages,
        "mode": "host_orchestrated",
        "parallelism": "Roles in a parallel stage can run concurrently; wait for all handoffs before starting the next stage.",
        "approval_gates": [
            "Review analysis and scope before implementation.",
            "Approve source edits and command execution.",
            "Require QA and applicable specialist review before completion.",
        ],
        "spawns_agents": False,
        "note": "AgentForge returns an executable orchestration plan for the connected host; the host decides whether to delegate parallel role cards. AgentForge does not launch model agents itself.",
    }
