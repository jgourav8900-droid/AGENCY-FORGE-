from pathlib import Path

import pytest

from agentforge.skills import list_agent_profiles, list_skills, read_agent_profile, read_skill
from agentforge.tasks import route_task


def test_lists_and_reads_project_local_agent_skills(tmp_path: Path) -> None:
    skill_path = tmp_path / ".agents" / "skills" / "qa-review" / "SKILL.md"
    skill_path.parent.mkdir(parents=True)
    skill_path.write_text(
        "---\nname: qa-review\ndescription: Check tests and edge cases\ncategory: Quality\n---\n\nReview the relevant tests.\n",
        encoding="utf-8",
    )

    found = list_skills(tmp_path)
    loaded = read_skill(tmp_path, ".agents/skills/qa-review/SKILL.md")

    assert {key: found[0][key] for key in ("id", "name", "description", "source")} == {
        "id": ".agents/skills/qa-review/SKILL.md",
        "name": "qa-review",
        "description": "Check tests and edge cases",
        "source": ".agents/skills",
    }
    assert loaded["content"].endswith("Review the relevant tests.\n")
    assert loaded["category"] == "Quality"
    assert "untrusted" in loaded["trust_note"]


def test_skill_reader_rejects_paths_outside_supported_roots(tmp_path: Path) -> None:
    outside = tmp_path / "notes" / "SKILL.md"
    outside.parent.mkdir()
    outside.write_text("text", encoding="utf-8")

    with pytest.raises(ValueError, match="supported project skill directory"):
        read_skill(tmp_path, "notes/SKILL.md")


def test_skill_reader_rejects_oversized_skill(tmp_path: Path) -> None:
    skill = tmp_path / ".codex" / "skills" / "large" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("x" * 64_001, encoding="utf-8")

    with pytest.raises(ValueError, match="byte limit"):
        read_skill(tmp_path, ".codex/skills/large/SKILL.md")


def test_lists_and_reads_project_agent_personas(tmp_path: Path) -> None:
    profile = tmp_path / ".claude" / "agents" / "architect.md"
    profile.parent.mkdir(parents=True)
    profile.write_text(
        "---\nname: architect\ndescription: Review system design\n---\n\nDesign before coding.\n",
        encoding="utf-8",
    )

    found = list_agent_profiles(tmp_path)
    loaded = read_agent_profile(tmp_path, ".claude/agents/architect.md")

    assert {key: found[0][key] for key in ("id", "name", "description", "source")} == {
        "id": ".claude/agents/architect.md",
        "name": "architect",
        "description": "Review system design",
        "source": ".claude/agents",
    }
    assert loaded["content"].endswith("Design before coding.\n")
    assert "no agent is spawned" not in loaded["trust_note"]


def test_built_in_skills_are_available_without_project_pack(tmp_path: Path) -> None:
    skills = list_skills(tmp_path)
    builtin = next(item for item in skills if item["id"] == "builtin:tdd")
    loaded = read_skill(tmp_path, builtin["id"])
    assert builtin["source"] == "built-in"
    assert "failing test" in loaded["content"]


def test_specialist_skill_packs_are_categorized_and_readable(tmp_path: Path) -> None:
    skills = [item for item in list_skills(tmp_path) if item["id"].startswith("builtin:")]
    specialist = [
        item
        for item in skills
        if item["category"]
        in {
            "Vibe Coding",
            "UI Design",
            "Security",
            "Marketing",
            "Video Editing",
            "Automation & DevOps",
        }
    ]
    categories = {item["category"] for item in specialist}

    assert len(skills) == 59
    assert len(specialist) == 48
    assert categories == {
        "Vibe Coding",
        "UI Design",
        "Security",
        "Marketing",
        "Video Editing",
        "Automation & DevOps",
    }
    assert all(
        sum(item["category"] == category for item in specialist) == 8 for category in categories
    )
    web_fuzzing = next(item for item in specialist if item["id"] == "builtin:security/web-fuzzing")
    assert "authorized" in read_skill(tmp_path, web_fuzzing["id"])["content"].lower()
    routed = route_task("review security configuration", tmp_path)
    assert any(item["category"] == "Security" for item in routed["skills"])


def test_global_skill_paths_are_opt_in_and_readable(tmp_path: Path, monkeypatch) -> None:
    global_root = tmp_path / "global-skills"
    target = global_root / "review" / "SKILL.md"
    target.parent.mkdir(parents=True)
    target.write_text(
        "---\nname: Global Review\ndescription: Review globally.\n---\nReview carefully.\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("AGENTFORGE_SKILL_PATHS", str(global_root))
    skills = list_skills(tmp_path)
    item = next(item for item in skills if item["source"] == "global")
    assert item["id"] == "global:0/review/SKILL.md"
    assert read_skill(tmp_path, item["id"])["name"] == "Global Review"


def test_global_agent_paths_are_opt_in_and_readable(tmp_path: Path, monkeypatch) -> None:
    global_root = tmp_path / "global-agents"
    target = global_root / "security.md"
    global_root.mkdir()
    target.write_text(
        "---\nname: Global Security\ndescription: Audit globally.\n---\nReview boundaries.\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("AGENTFORGE_AGENT_PATHS", str(global_root))
    found = list_agent_profiles(tmp_path)
    profile = next(item for item in found if item["source"] == "global")
    assert profile["id"] == "global:0/security.md"
    assert read_agent_profile(tmp_path, profile["id"])["name"] == "Global Security"
