from pathlib import Path

import pytest

pytest.importorskip("mcp")

from agentforge import mcp_server


def test_mcp_tools_stay_inside_configured_root(tmp_path: Path, monkeypatch) -> None:
    project = tmp_path / "project"
    outside = tmp_path / "outside"
    project.mkdir()
    outside.mkdir()
    monkeypatch.setattr(mcp_server, "PROJECT_ROOT", project.resolve())

    assert Path(mcp_server._safe_root(".")).resolve() == project.resolve()
    with pytest.raises(ValueError, match="inside configured project root"):
        mcp_server._safe_root(str(outside))
    with pytest.raises(ValueError, match="inside configured project root"):
        mcp_server._safe_root("../outside")


def test_mcp_exposes_expected_tools_and_prompt() -> None:
    tool_names = {tool.name for tool in mcp_server.mcp._tool_manager.list_tools()}
    prompt_names = {prompt.name for prompt in mcp_server.mcp._prompt_manager.list_prompts()}

    assert {
        "inspect_project",
        "check_project",
        "draft_plan",
        "review_project",
        "verification_plan",
        "prepare_task",
        "remember_project_learning",
        "search_project_memory",
        "list_project_memory",
        "forget_project_memory",
        "route_task",
        "list_skills",
        "read_skill",
        "list_agent_profiles",
        "read_agent_profile",
        "code_graph",
        "find_callers",
        "code_impact",
        "search_code",
        "diff_impact",
        "pr_summary",
        "database_inspect",
        "review_writing",
        "apply_patch",
    } <= tool_names
    assert "build_with_agent" in prompt_names
