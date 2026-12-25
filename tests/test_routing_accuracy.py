"""Golden prompts guard the most useful built-in routing decisions."""

from pathlib import Path

import pytest

from agentforge.tasks import route_task

ROOT = Path(__file__).resolve().parents[1]

# Keep prompts representative of real user goals. Expected IDs are stable public
# built-in identifiers; each case checks both the top skill and persona.
GOLDEN_ROUTES = [
    ("write a failing test for input validation", "builtin:tdd", "builtin:qa"),
    (
        "debug this crash and trace the root cause",
        "builtin:systematic-debug",
        "builtin:implementer",
    ),
    ("review the pull request diff for regressions", "builtin:code-review", "builtin:qa"),
    ("audit authentication permissions and secrets", "builtin:security-audit", "builtin:security"),
    ("refactor this module without changing behavior", "builtin:refactor", "builtin:implementer"),
    (
        "design a backward compatible API endpoint contract",
        "builtin:api-design",
        "builtin:architect",
    ),
    (
        "update the README setup guide with accurate commands",
        "builtin:documentation",
        "builtin:documentation",
    ),
    (
        "benchmark latency and optimize slow request handling",
        "builtin:performance",
        "builtin:architect",
    ),
    (
        "migrate the postgres schema with rollback support",
        "builtin:database-migration",
        "builtin:database",
    ),
    ("configure CI pipeline and publish a release", "builtin:ci-release", "builtin:release"),
    ("fix flaky Playwright browser tests", "builtin:vibe-coding/playwright", "builtin:qa"),
    (
        "find SQL injection vulnerability in query handling",
        "builtin:security-audit",
        "builtin:security",
    ),
    (
        "create a database migration for a new user column",
        "builtin:database-migration",
        "builtin:database",
    ),
    (
        "write release notes and package distribution checklist",
        "builtin:ci-release",
        "builtin:release",
    ),
    (
        "document the README behavior and setup examples",
        "builtin:documentation",
        "builtin:documentation",
    ),
    (
        "investigate frontend performance and web vitals",
        "builtin:ui-design/frontend-performance",
        "builtin:architect",
    ),
    (
        "audit accessibility barriers in this React UI",
        "builtin:ui-design/accessibility-review",
        "builtin:architect",
    ),
    (
        "review Terraform infrastructure for risky changes",
        "builtin:automation-devops/terraform-review",
        "builtin:architect",
    ),
    (
        "edit this marketing landing page copy",
        "builtin:marketing/landing-page-copy",
        "builtin:implementer",
    ),
    ("edit voice narration and transcript", "builtin:voice-editing", "builtin:documentation"),
    ("create a storyboard for a video", "builtin:video-editing/storyboard", "builtin:implementer"),
    (
        "build an MCP server tool integration",
        "builtin:vibe-coding/mcp-builder",
        "builtin:implementer",
    ),
    ("check test coverage for a parser regression", "builtin:tdd", "builtin:qa"),
    (
        "fix a dependency vulnerability in the supply chain",
        "builtin:security/supply-chain-audit",
        "builtin:security",
    ),
    ("design a service API boundary and architecture", "builtin:api-design", "builtin:architect"),
    (
        "break this coding goal into spec-first reviewable slices",
        "builtin:vibe-coding/get-shit-done",
        "builtin:implementer",
    ),
    (
        "query SQLite transaction behavior and schema",
        "builtin:database-migration",
        "builtin:database",
    ),
    (
        "configure a GitHub Actions CI pipeline",
        "builtin:automation-devops/ci-pipeline",
        "builtin:release",
    ),
]


@pytest.mark.parametrize(("goal", "expected_skill", "expected_agent"), GOLDEN_ROUTES)
def test_route_task_golden_top_skill_and_persona(
    goal: str, expected_skill: str, expected_agent: str
) -> None:
    routed = route_task(goal, ROOT)

    assert routed["skills"], f"No skill returned for: {goal}"
    assert routed["agent_profiles"], f"No persona returned for: {goal}"
    assert routed["skills"][0]["id"] == expected_skill
    assert routed["agent_profiles"][0]["id"] == expected_agent
