from agentforge.workflows import plan_agent_workflow


def test_workflow_groups_independent_review_roles_into_parallel_stages(tmp_path) -> None:
    workflow = plan_agent_workflow("review API security and tests", tmp_path)

    stages = {stage["id"]: stage for stage in workflow["stages"]}
    roles = {role["role_id"]: role for role in workflow["roles"]}

    assert stages["analysis"]["mode"] == "parallel"
    assert stages["implementation"]["depends_on"] == ["analysis"]
    assert stages["review"]["mode"] == "parallel"
    assert stages["review"]["depends_on"] == ["implementation"]
    assert roles["implementer"]["depends_on"] == stages["analysis"]["role_steps"]
    assert {"qa-review", "security-review"} <= set(roles)
    assert workflow["spawns_agents"] is False


def test_simple_workflow_still_has_implementation_and_qa_stages(tmp_path) -> None:
    workflow = plan_agent_workflow("add a small settings page", tmp_path)

    assert [stage["id"] for stage in workflow["stages"]] == ["implementation", "review"]
    assert workflow["roles"][-1]["profile_id"] == "builtin:qa"


def test_specialist_matching_normalizes_synonyms_and_finds_project_roles(tmp_path) -> None:
    profile = tmp_path / ".agents" / "agents" / "threat-model.md"
    profile.parent.mkdir(parents=True)
    profile.write_text(
        "---\nname: Threat Model Analyst\ndescription: Review authentication and server input validation boundaries.\n---\nTrace attack paths.\n",
        encoding="utf-8",
    )

    workflow = plan_agent_workflow("audit authentication testing and server input", tmp_path)

    assert any(role["profile_id"] == "builtin:security" for role in workflow["roles"])
    assert any(role["profile_id"] == "builtin:qa" for role in workflow["roles"])
    custom = [
        role for role in workflow["roles"] if role["profile_id"] == ".agents/agents/threat-model.md"
    ]
    assert {role["stage"] for role in custom} == {"analysis", "review"}
    assert all(role["matched_terms"] for role in custom)
